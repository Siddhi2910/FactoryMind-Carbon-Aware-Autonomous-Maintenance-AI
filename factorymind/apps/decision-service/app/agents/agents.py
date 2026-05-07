from __future__ import annotations

import math
from datetime import datetime
from typing import Any

from ..graph.state import Proposal


def sentinel_agent(state: dict[str, Any]) -> tuple[Proposal, dict[str, Any]]:
    analyzed = state.get("analyzed", {})
    shadow = state.get("shadow", {})
    msg = {
        "agent": "Sentinel Agent",
        "role": "analysis",
        "message": "Telemetry anomaly assessment and failure risk signal.",
        "data": {
            "anomaly_score": analyzed.get("anomaly_score"),
            "health_class": analyzed.get("health_class"),
            "failure_risk": analyzed.get("failure_risk"),
            "urgency": analyzed.get("urgency"),
            "tta_hours": analyzed.get("tta_hours"),
            "features": analyzed.get("features", {}),
        },
    }

    risk = float(analyzed.get("failure_risk") or 0.0)
    urgency = str(analyzed.get("urgency") or "low")
    pref = "continue_under_watch"
    if urgency in ("high", "critical") or risk >= 0.75:
        pref = "reduce_load_and_inspect"
    if urgency == "critical" or risk >= 0.88:
        pref = "repair_now"

    proposal: Proposal = {
        "agent": "Sentinel Agent",
        "option_adjustments": {"preferred": pref, "risk": risk, "urgency": urgency},
        "notes": f"Risk={risk:.2f}, urgency={urgency}. Prefer {pref} to limit failure probability.",
        "confidence": float(min(0.95, 0.55 + risk * 0.5)),
    }
    return proposal, msg


def carbon_accountant_agent(state: dict[str, Any]) -> tuple[Proposal, dict[str, Any]]:
    shadow = state.get("shadow", {})
    grid_region = (shadow.get("carbon_context") or {}).get("grid_region", "US-MIDWEST")
    grid_intensity = _grid_intensity_kg_per_kwh(grid_region)
    energy_kw = float(shadow.get("energy_intensity_kw_est") or 5.0)
    failure_risk = float(shadow.get("failure_risk") or 0.0)

    msg = {
        "agent": "Carbon Accountant Agent",
        "role": "analysis",
        "message": "Estimates carbon impacts by option including logistics, emergency repair, delay emissions, and wasted energy.",
        "data": {"grid_region": grid_region, "grid_intensity_kgco2e_per_kwh": grid_intensity, "energy_kw_est": energy_kw},
    }

    # High risk => emergency repair probability grows if delayed
    emergency_mult = 1.0 + 2.0 * failure_risk
    proposal: Proposal = {
        "agent": "Carbon Accountant Agent",
        "option_adjustments": {
            "grid_intensity": grid_intensity,
            "energy_kw": energy_kw,
            "emergency_mult": emergency_mult,
        },
        "notes": "Delays increase expected emergency repair + wasted energy emissions; prefer controlled mitigation if risk is elevated.",
        "confidence": 0.78,
    }
    return proposal, msg


def production_agent(state: dict[str, Any]) -> tuple[Proposal, dict[str, Any]]:
    shadow = state.get("shadow", {})
    crit = int((shadow.get("asset") or {}).get("criticality") or 3)
    urgency = str(shadow.get("urgency") or "low")

    downtime_sensitivity = 2000.0 * (1.0 + (crit - 3) * 0.6)  # $/hr baseline scaled
    if urgency in ("high", "critical"):
        downtime_sensitivity *= 1.15

    msg = {
        "agent": "Production Agent",
        "role": "analysis",
        "message": "Evaluates throughput sensitivity, production targets, and downtime cost exposure.",
        "data": {"criticality": crit, "downtime_cost_usd_per_hr_est": downtime_sensitivity},
    }

    preferred = "continue_under_watch" if crit <= 3 else "reduce_load_and_inspect"
    proposal: Proposal = {
        "agent": "Production Agent",
        "option_adjustments": {"downtime_cost_per_hr": downtime_sensitivity, "preferred": preferred},
        "notes": f"Criticality={crit}. Downtime is expensive; prefer {preferred} unless risk is extreme.",
        "confidence": 0.74,
    }
    return proposal, msg


def maintenance_planner_agent(state: dict[str, Any]) -> tuple[Proposal, dict[str, Any]]:
    shadow = state.get("shadow", {})
    overdue_factor = float((shadow.get("maintenance_summary") or {}).get("overdue_factor") or 0.0)
    urgency = str(shadow.get("urgency") or "low")

    # Simple feasibility model
    next_shift_hours = 10.0
    has_spares = True
    backlog_hours = 18.0
    feasible_now = urgency in ("high", "critical") or overdue_factor > 0.3

    msg = {
        "agent": "Maintenance Planner Agent",
        "role": "analysis",
        "message": "Evaluates technician window, spare parts availability, inspection feasibility, and backlog.",
        "data": {"overdue_factor": overdue_factor, "backlog_hours": backlog_hours, "next_shift_hours": next_shift_hours, "has_spares": has_spares},
    }

    preferred = "next_shift_replacement" if feasible_now else "delay_until_scheduled_downtime"
    if urgency in ("high", "critical"):
        preferred = "reduce_load_and_inspect"

    proposal: Proposal = {
        "agent": "Maintenance Planner Agent",
        "option_adjustments": {"feasible_now": feasible_now, "has_spares": has_spares, "preferred": preferred},
        "notes": f"Feasible_now={feasible_now}. Recommend {preferred} to balance readiness and operational needs.",
        "confidence": 0.70,
    }
    return proposal, msg


def sustainability_agent(state: dict[str, Any]) -> tuple[Proposal, dict[str, Any]]:
    mode = str(state.get("policy_mode") or "balanced")
    shadow = state.get("shadow", {})
    grid_region = (shadow.get("carbon_context") or {}).get("grid_region", "US-MIDWEST")
    grid_intensity = _grid_intensity_kg_per_kwh(grid_region)

    penalty = 1.0
    if mode == "sustainability_first":
        penalty = 1.25
    elif mode == "production_first":
        penalty = 0.85
    elif mode == "safety_critical":
        penalty = 1.10

    msg = {
        "agent": "Sustainability Agent",
        "role": "analysis",
        "message": "Evaluates policy thresholds, carbon penalties, and sustainability targets.",
        "data": {"policy_mode": mode, "carbon_penalty_multiplier": penalty, "grid_intensity": grid_intensity},
    }

    preferred = "reduce_load_and_inspect" if penalty >= 1.0 else "continue_under_watch"
    proposal: Proposal = {
        "agent": "Sustainability Agent",
        "option_adjustments": {"carbon_penalty": penalty, "preferred": preferred},
        "notes": "Delaying into emergency repair often increases emissions; prefer mitigation if carbon penalties apply.",
        "confidence": 0.72,
    }
    return proposal, msg


def _grid_intensity_kg_per_kwh(region: str) -> float:
    # Lightweight demo table (can be replaced by carbon-service API)
    table = {
        "US-MIDWEST": 0.52,
        "US-WEST": 0.32,
        "EU-DE": 0.41,
        "EU-FR": 0.08,
    }
    return float(table.get(region, 0.50))

