from __future__ import annotations

import asyncio
import json
import logging
from datetime import datetime, timezone
from typing import Any

import redis.asyncio as redis
from fastapi import FastAPI
from sqlalchemy import select, update

from factorymind_shared.config import settings
from factorymind_shared.db.models import Asset, DecisionRequest
from factorymind_shared.db.session import SessionLocal
from factorymind_shared.events.bus import EventBus, consume
from factorymind_shared.events.envelope import EventEnvelope
from factorymind_shared.events.topics import COMPLIANCE_EVENTS, DECISION_REQUESTS, DECISION_RESULTS

from .graph.workflow import build_workflow
from .persist import (
    persist_compliance_report,
    persist_messages,
    persist_options,
    persist_result,
    persist_shadow_snapshot,
    upsert_decision_request,
)

log = logging.getLogger("factorymind.decision-service")


def _redis() -> redis.Redis:
    return redis.from_url(settings.redis_dsn, decode_responses=True)


workflow = build_workflow()


async def _handle(env: EventEnvelope) -> asyncio.Future:
    async def _do() -> None:
        if not env.asset_id:
            return

        r = _redis()
        raw_shadow = await r.get(f"shadow:{env.tenant_id}:{env.asset_id}")
        shadow = {}
        if raw_shadow:
            try:
                shadow = json.loads(raw_shadow).get("shadow") or {}
            except Exception:
                shadow = {}

        policy_mode = str((env.data or {}).get("policy_mode") or settings.POLICY_MODE)
        weights = (env.data or {}).get("weights") or {
            "risk": settings.WEIGHT_RISK,
            "carbon": settings.WEIGHT_CARBON,
            "downtime": settings.WEIGHT_DOWNTIME,
            "cost": settings.WEIGHT_COST,
        }

        # Ensure we can resolve plant_id and asset metadata
        resolved_plant_id = None
        decision_result_id = None
        report_json: dict[str, Any] = {}
        async with SessionLocal() as session:
            aq = await session.execute(select(Asset).where(Asset.id == env.asset_id))
            asset = aq.scalar_one_or_none()
            if not asset:
                return
            resolved_plant_id = asset.plant_id

            req = await upsert_decision_request(
                session,
                tenant_id=env.tenant_id,
                plant_id=asset.plant_id,
                asset_id=asset.id,
                correlation_id=env.correlation_id,
                context={"source": env.source, "policy_mode": policy_mode, "weights": weights, "trigger": (env.data or {}).get("context", {})},
            )

            state: dict[str, Any] = {
                "tenant_id": env.tenant_id,
                "plant_id": asset.plant_id,
                "asset_id": asset.id,
                "correlation_id": req.id,
                "causation_id": env.event_id,
                "ts": datetime.now(timezone.utc),
                "policy_mode": policy_mode,
                "weights": weights,
                "shadow": shadow,
                "analyzed": env.data or {},
                "proposals": [],
                "agent_messages": [],
            }

            final = await workflow.ainvoke(state)

            # Persist messages, options, result, compliance report, and shadow snapshot
            await persist_messages(session, tenant_id=env.tenant_id, request_id=req.id, messages=final.get("agent_messages", []))
            await persist_options(session, tenant_id=env.tenant_id, request_id=req.id, options=final.get("options", []))
            decision_result = await persist_result(
                session,
                tenant_id=env.tenant_id,
                request_id=req.id,
                recommended_option_key=final["recommended_option_key"],
                confidence=final["recommendation_confidence"],
                rationale=final["rationale"],
                rejected=final.get("rejected_alternatives", {}),
                requires_human_approval=True,
            )
            decision_result_id = decision_result.id
            report_json = final.get("compliance_report") or {}
            await persist_compliance_report(session, tenant_id=env.tenant_id, decision_result_id=decision_result_id, report_json=report_json)

            # Update shadow with decision + short discussion summary
            shadow_out = shadow or {}
            shadow_out["decision_options"] = final.get("options", [])
            shadow_out["agent_discussion_summary"] = _summarize(final.get("proposals", []))
            shadow_out["recommendation"] = final.get("recommended_option_key")
            shadow_out["recommendation_confidence"] = final.get("recommendation_confidence")

            await persist_shadow_snapshot(session, tenant_id=env.tenant_id, plant_id=asset.plant_id, asset_id=asset.id, ts=datetime.now(timezone.utc), shadow=shadow_out)

            req.status = "completed"
            await session.commit()

        await r.set(
            f"shadow:{env.tenant_id}:{env.asset_id}",
            json.dumps({"tenant_id": str(env.tenant_id), "plant_id": str(env.plant_id or resolved_plant_id), "asset_id": str(env.asset_id), "ts": datetime.now(timezone.utc).isoformat(), "shadow": shadow_out}),
            ex=60 * 30,
        )

        # Publish decision result and compliance event
        bus = EventBus(client_id="decision-service")
        await bus.start()
        try:
            await bus.publish(
                EventEnvelope(
                    topic=DECISION_RESULTS,
                    event_type="decision.result",
                    tenant_id=env.tenant_id,
                    plant_id=env.plant_id or resolved_plant_id,
                    asset_id=env.asset_id,
                    correlation_id=env.correlation_id,
                    causation_id=env.event_id,
                    source="decision-service.negotiator",
                    data={
                        "ts": datetime.now(timezone.utc).isoformat(),
                        "decision_request_id": str(env.correlation_id) if env.correlation_id else None,
                        "recommended_option_key": shadow_out["recommendation"],
                        "confidence": shadow_out["recommendation_confidence"],
                        "options": shadow_out.get("decision_options", []),
                        "rationale": final.get("rationale"),
                        "requires_human_approval": True,
                        "shadow": shadow_out,
                    },
                )
            )
            await bus.publish(
                EventEnvelope(
                    topic=COMPLIANCE_EVENTS,
                    event_type="compliance.report.generated",
                    tenant_id=env.tenant_id,
                    plant_id=env.plant_id or resolved_plant_id,
                    asset_id=env.asset_id,
                    correlation_id=env.correlation_id,
                    causation_id=env.event_id,
                    source="decision-service.compliance",
                    data={"decision_result_id": str(decision_result_id), "title": report_json.get("title"), "shadow": shadow_out},
                )
            )
        finally:
            await bus.stop()

    return asyncio.ensure_future(_do())


def _summarize(proposals: list[dict[str, Any]]) -> str:
    if not proposals:
        return ""
    parts = []
    for p in proposals:
        agent = p.get("agent")
        notes = p.get("notes")
        parts.append(f"{agent}: {notes}")
    return " | ".join(parts)[:900]


async def _start_consumer() -> None:
    await consume(
        group_id="decision-service",
        topics=[DECISION_REQUESTS],
        handler=_handle,
        client_id="decision-service",
        concurrency=16,
    )


def create_app() -> FastAPI:
    app = FastAPI(title="FactoryMind Decision Service", version="0.1.0")

    @app.on_event("startup")
    async def _startup() -> None:
        logging.basicConfig(level=getattr(logging, settings.LOG_LEVEL.upper(), logging.INFO))
        app.state.consumer_task = asyncio.create_task(_start_consumer())
        log.info("startup complete")

    @app.on_event("shutdown")
    async def _shutdown() -> None:
        t = getattr(app.state, "consumer_task", None)
        if t:
            t.cancel()
        log.info("shutdown complete")

    @app.get("/health")
    async def health() -> dict[str, Any]:
        return {"status": "ok"}

    return app


app = create_app()

