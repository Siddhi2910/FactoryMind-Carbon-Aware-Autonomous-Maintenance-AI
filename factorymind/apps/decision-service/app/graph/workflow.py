from __future__ import annotations

import asyncio
from datetime import datetime, timezone
from typing import Any

from langgraph.graph import END, START, StateGraph

from ..agents.agents import (
    carbon_accountant_agent,
    maintenance_planner_agent,
    production_agent,
    sentinel_agent,
    sustainability_agent,
)
from .state import DecisionState, OptionEval


async def gather_proposals(state: DecisionState) -> DecisionState:
    # Run the required agents concurrently, collecting proposals and messages into shared state.
    loop = asyncio.get_running_loop()
    calls = [
        loop.run_in_executor(None, sentinel_agent, state),
        loop.run_in_executor(None, carbon_accountant_agent, state),
        loop.run_in_executor(None, production_agent, state),
        loop.run_in_executor(None, maintenance_planner_agent, state),
        loop.run_in_executor(None, sustainability_agent, state),
    ]
    results = await asyncio.gather(*calls)
    proposals = list(state.get("proposals", []))
    agent_messages = list(state.get("agent_messages", []))
    for proposal, msg in results:
        proposals.append(proposal)
        agent_messages.append(msg)
    state["proposals"] = proposals
    state["agent_messages"] = agent_messages
    return state


async def negotiate(state: DecisionState) -> DecisionState:
    shadow = state.get("shadow", {})
    analyzed = state.get("analyzed", {})
    weights = state.get("weights") or {"risk": 0.4, "carbon": 0.2, "downtime": 0.3, "cost": 0.1}

    risk = float(shadow.get("failure_risk") or analyzed.get("failure_risk") or 0.0)
    urgency = str(shadow.get("urgency") or analyzed.get("urgency") or "low")
    energy_kw = float(shadow.get("energy_intensity_kw_est") or 5.0)
    crit = int((shadow.get("asset") or {}).get("criticality") or 3)

    # pull agent adjustments
    adj: dict[str, Any] = {}
    for p in state.get("proposals", []):
        adj.update(p.get("option_adjustments", {}))

    downtime_cost_per_hr = float(adj.get("downtime_cost_per_hr") or 2500.0)
    grid_intensity = float(adj.get("grid_intensity") or 0.5)
    carbon_penalty = float(adj.get("carbon_penalty") or 1.0)
    emergency_mult = float(adj.get("emergency_mult") or 1.0)

    base_options = _default_options()
    options: list[OptionEval] = []
    for opt in base_options:
        hours = float(opt["hours"])
        downtime_hr = float(opt["downtime_hr"])
        maint_cost = float(opt["maint_cost"])
        prod_impact = float(opt["prod_impact"])

        # expected carbon: logistics + wasted energy + emergency tail risk
        wasted_kwh = energy_kw * hours
        carbon = (wasted_kwh * grid_intensity) + float(opt["logistics_kg"]) + float(opt["repair_kg"])
        carbon *= carbon_penalty
        if opt["key"] in ("delay_24h", "delay_until_scheduled_downtime", "continue_under_watch"):
            carbon *= (1.0 + 0.35 * risk * emergency_mult)

        # downtime cost
        downtime_cost = downtime_hr * downtime_cost_per_hr * (1.0 + (crit - 3) * 0.25)
        if opt["key"] == "controlled_shutdown":
            downtime_cost *= 1.35

        # residual risk after option
        rr = risk
        if opt["key"] in ("repair_now", "next_shift_replacement"):
            rr = max(0.05, risk * 0.20)
        elif opt["key"] == "reduce_load_and_inspect":
            rr = max(0.10, risk * 0.45)
        elif opt["key"] in ("delay_24h",):
            rr = min(0.98, risk * 1.10 + 0.05)
        elif opt["key"] in ("delay_until_scheduled_downtime",):
            rr = min(0.99, risk * 1.18 + 0.08)
        elif opt["key"] == "continue_under_watch":
            rr = min(0.995, risk * 1.05 + 0.04)
        elif opt["key"] == "controlled_shutdown":
            rr = max(0.02, risk * 0.25)

        conf = _option_confidence(opt["key"], urgency, risk)

        # normalize terms (lower is better)
        norm_risk = rr
        norm_carbon = _clip(carbon / 250.0, 0.0, 1.0)
        norm_downtime = _clip(downtime_cost / 50000.0, 0.0, 1.0)
        norm_cost = _clip(maint_cost / 12000.0, 0.0, 1.0)

        weighted = (
            weights.get("risk", 0.4) * norm_risk
            + weights.get("carbon", 0.2) * norm_carbon
            + weights.get("downtime", 0.3) * norm_downtime
            + weights.get("cost", 0.1) * norm_cost
        )

        options.append(
            {
                "option_key": opt["key"],
                "label": opt["label"],
                "carbon_kgco2e": float(carbon),
                "downtime_cost_usd": float(downtime_cost),
                "maintenance_cost_usd": float(maint_cost),
                "production_impact_score": float(prod_impact),
                "residual_risk": float(rr),
                "confidence": float(conf),
                "weighted_score": float(weighted),
                "breakdown": {
                    "hours": hours,
                    "downtime_hr": downtime_hr,
                    "grid_intensity": grid_intensity,
                    "energy_kw": energy_kw,
                    "weights": weights,
                    "normalized": {"risk": norm_risk, "carbon": norm_carbon, "downtime": norm_downtime, "cost": norm_cost},
                },
            }
        )

    options.sort(key=lambda o: o["weighted_score"])
    best = options[0]
    rejected = {o["option_key"]: {"score": o["weighted_score"], "why": "Higher weighted tradeoff score"} for o in options[1:]}

    preferred_votes: dict[str, int] = {}
    for p in state.get("proposals", []):
        pref = p.get("option_adjustments", {}).get("preferred")
        if pref:
            preferred_votes[str(pref)] = preferred_votes.get(str(pref), 0) + 1

    rationale = (
        "Negotiator Agent selected the option with the best weighted tradeoff across risk, carbon, downtime, and cost "
        f"under policy_mode={state.get('policy_mode','balanced')}. "
        f"Risk={risk:.2f}, urgency={urgency}, top_votes={preferred_votes}."
    )

    state["options"] = options
    state["recommended_option_key"] = best["option_key"]
    state["recommendation_confidence"] = float(_clip(best["confidence"] * (1.05 - best["weighted_score"]), 0.2, 0.95))
    state["rationale"] = rationale
    state["rejected_alternatives"] = rejected
    return state


async def compliance(state: DecisionState) -> DecisionState:
    # Build an audit-ready compliance record aligned for compliance workflows
    now = datetime.now(timezone.utc)
    shadow = state.get("shadow", {})
    report = {
        "title": "Audit-ready carbon decision report aligned for compliance workflows",
        "generated_at": now.isoformat(),
        "asset": shadow.get("asset"),
        "telemetry_snapshot": shadow.get("latest_telemetry"),
        "anomaly_details": {
            "anomaly_score": shadow.get("anomaly_score"),
            "health_class": shadow.get("health_class"),
            "failure_risk": shadow.get("failure_risk"),
            "urgency": shadow.get("urgency"),
            "tta_hours": shadow.get("tta_hours"),
        },
        "options_generated": state.get("options", []),
        "agent_proposals": state.get("proposals", []),
        "agent_messages": state.get("agent_messages", []),
        "selected_action": {
            "recommended_option_key": state.get("recommended_option_key"),
            "confidence": state.get("recommendation_confidence"),
            "rationale": state.get("rationale"),
        },
        "reasons_alternatives_rejected": state.get("rejected_alternatives", {}),
        "carbon_saved_or_emitted": _carbon_delta_summary(state.get("options", []), state.get("recommended_option_key")),
        "downtime_avoided_or_incurred": _downtime_delta_summary(state.get("options", []), state.get("recommended_option_key")),
        "event_log": state.get("agent_messages", []),
        "approver_metadata": {"approved_by": None, "approved_at": None, "override": None},
    }
    state["compliance_report"] = report  # type: ignore[typeddict-item]
    return state


def build_workflow():
    g: StateGraph = StateGraph(DecisionState)  # type: ignore[arg-type]
    g.add_node("gather_proposals", gather_proposals)
    g.add_node("negotiate", negotiate)
    g.add_node("compliance", compliance)

    g.add_edge(START, "gather_proposals")
    g.add_edge("gather_proposals", "negotiate")
    g.add_edge("negotiate", "compliance")
    g.add_edge("compliance", END)
    return g.compile()


def _default_options() -> list[dict[str, Any]]:
    return [
        {"key": "repair_now", "label": "Repair now (immediate intervention)", "hours": 2, "downtime_hr": 3.5, "maint_cost": 9000, "prod_impact": 0.85, "logistics_kg": 18, "repair_kg": 32},
        {"key": "reduce_load_and_inspect", "label": "Reduce load and inspect", "hours": 6, "downtime_hr": 1.0, "maint_cost": 2200, "prod_impact": 0.35, "logistics_kg": 6, "repair_kg": 6},
        {"key": "delay_24h", "label": "Delay 24h", "hours": 24, "downtime_hr": 0.0, "maint_cost": 1500, "prod_impact": 0.10, "logistics_kg": 3, "repair_kg": 0},
        {"key": "delay_until_scheduled_downtime", "label": "Delay until scheduled downtime", "hours": 48, "downtime_hr": 0.5, "maint_cost": 1800, "prod_impact": 0.15, "logistics_kg": 4, "repair_kg": 4},
        {"key": "continue_under_watch", "label": "Continue under watch (increased monitoring)", "hours": 12, "downtime_hr": 0.0, "maint_cost": 700, "prod_impact": 0.05, "logistics_kg": 2, "repair_kg": 0},
        {"key": "controlled_shutdown", "label": "Controlled shutdown", "hours": 1, "downtime_hr": 6.0, "maint_cost": 1200, "prod_impact": 0.95, "logistics_kg": 4, "repair_kg": 2},
        {"key": "next_shift_replacement", "label": "Next-shift replacement", "hours": 10, "downtime_hr": 2.0, "maint_cost": 6500, "prod_impact": 0.55, "logistics_kg": 10, "repair_kg": 18},
    ]


def _option_confidence(option_key: str, urgency: str, risk: float) -> float:
    base = 0.62
    if option_key in ("repair_now", "controlled_shutdown"):
        base += 0.08
    if option_key in ("delay_24h", "delay_until_scheduled_downtime") and urgency in ("high", "critical"):
        base -= 0.12
    base += 0.12 * min(1.0, risk)
    return float(_clip(base, 0.2, 0.95))


def _clip(x: float, lo: float, hi: float) -> float:
    return float(max(lo, min(hi, x)))


def _carbon_delta_summary(options: list[dict[str, Any]], best_key: str | None) -> dict[str, Any]:
    if not options or not best_key:
        return {}
    best = next((o for o in options if o["option_key"] == best_key), None)
    if not best:
        return {}
    worst = max(options, key=lambda o: o["carbon_kgco2e"])
    return {"best_kgco2e": best["carbon_kgco2e"], "worst_kgco2e": worst["carbon_kgco2e"], "delta_kgco2e": worst["carbon_kgco2e"] - best["carbon_kgco2e"]}


def _downtime_delta_summary(options: list[dict[str, Any]], best_key: str | None) -> dict[str, Any]:
    if not options or not best_key:
        return {}
    best = next((o for o in options if o["option_key"] == best_key), None)
    if not best:
        return {}
    worst = max(options, key=lambda o: o["downtime_cost_usd"])
    return {"best_downtime_cost_usd": best["downtime_cost_usd"], "worst_downtime_cost_usd": worst["downtime_cost_usd"], "delta_usd": worst["downtime_cost_usd"] - best["downtime_cost_usd"]}

