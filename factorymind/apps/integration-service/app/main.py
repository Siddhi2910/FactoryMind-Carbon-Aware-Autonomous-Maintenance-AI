from __future__ import annotations

import asyncio
import json
import logging
import uuid
from datetime import datetime, timezone
from typing import Any

import httpx
import redis.asyncio as redis
from fastapi import FastAPI
from sqlalchemy import select

from factorymind_shared.config import settings
from factorymind_shared.db.models import Asset, IntegrationLog, PolicyProfile, WorkOrder
from factorymind_shared.db.session import SessionLocal
from factorymind_shared.events.bus import EventBus, consume
from factorymind_shared.events.envelope import EventEnvelope
from factorymind_shared.events.topics import DECISION_RESULTS, WORKORDERS_CREATED

log = logging.getLogger("factorymind.integration-service")


def _redis() -> redis.Redis:
    return redis.from_url(settings.redis_dsn, decode_responses=True)


async def _handle(env: EventEnvelope) -> asyncio.Future:
    async def _do() -> None:
        if not env.asset_id or not env.plant_id:
            return

        data = env.data or {}
        shadow = data.get("shadow") or {}
        risk = float(shadow.get("failure_risk") or 0.0)
        urgency = str(shadow.get("urgency") or "low")
        recommended = str(data.get("recommended_option_key") or "")
        requires_approval = bool(data.get("requires_human_approval", True))

        async with SessionLocal() as session:
            # policy thresholds
            pq = await session.execute(select(PolicyProfile).where(PolicyProfile.tenant_id == env.tenant_id).order_by(PolicyProfile.created_at.asc()).limit(1))
            policy = pq.scalar_one_or_none()
            th = (policy.thresholds if policy else {}) or {}
            min_risk = float(th.get("auto_work_order_min_risk", 0.70))
            min_urgency = str(th.get("auto_work_order_min_urgency", "high"))
            human_required = bool(th.get("human_approval_required", True))

            should_create = (risk >= min_risk) or (urgency in ("high", "critical") and min_urgency in ("high", "critical"))
            if recommended in ("repair_now", "controlled_shutdown"):
                should_create = True

            if not should_create:
                return

            aq = await session.execute(select(Asset).where(Asset.id == env.asset_id))
            asset = aq.scalar_one_or_none()
            if not asset:
                return

            summary = f"{recommended.replace('_', ' ').title()} for {asset.name}"
            description = (
                f"FactoryMind decision recommendation: {recommended}\n\n"
                f"Confidence: {data.get('confidence')}\n"
                f"Rationale: {data.get('rationale')}\n"
                f"Risk: {risk:.2f} urgency={urgency}\n"
                "This is a draft work order for human approval/override and CMMS dispatch."
            )
            wo = WorkOrder(
                tenant_id=env.tenant_id,
                plant_id=env.plant_id,
                asset_id=env.asset_id,
                decision_result_id=None,
                status="draft" if (requires_approval or human_required) else "approved",
                priority="high" if urgency in ("high", "critical") else "medium",
                summary=summary,
                description=description,
                scheduled_for=None,
                payload={"source": "FactoryMind", "recommended_option_key": recommended, "shadow": shadow},
            )
            session.add(wo)
            await session.flush()

            # Create integration logs (mock SAP PM / Maximo / webhook)
            for integration in ("sap_pm", "maximo", "generic_webhook"):
                session.add(
                    IntegrationLog(
                        tenant_id=env.tenant_id,
                        integration=integration,
                        direction="outbound",
                        status="queued",
                        attempts=0,
                        payload={"work_order_id": str(wo.id), "integration": integration, "payload": wo.payload},
                        related_work_order_id=wo.id,
                    )
                )
            await session.commit()

        # Enqueue for retry worker (mock webhook send)
        rds = _redis()
        await rds.lpush("integration:queue", json.dumps({"tenant_id": str(env.tenant_id), "work_order_id": str(wo.id)}))

        bus = EventBus(client_id="integration-service")
        await bus.start()
        try:
            await bus.publish(
                EventEnvelope(
                    topic=WORKORDERS_CREATED,
                    event_type="workorder.created",
                    tenant_id=env.tenant_id,
                    plant_id=env.plant_id,
                    asset_id=env.asset_id,
                    correlation_id=env.correlation_id,
                    causation_id=env.event_id,
                    source="integration-service",
                    data={"work_order_id": str(wo.id), "status": wo.status, "summary": wo.summary},
                )
            )
        finally:
            await bus.stop()

    return asyncio.ensure_future(_do())


async def _consumer_loop() -> None:
    await consume(group_id="integration-service", topics=[DECISION_RESULTS], handler=_handle, client_id="integration-service", concurrency=16)


async def _retry_worker() -> None:
    rds = _redis()
    async with httpx.AsyncClient(timeout=5.0) as client:
        while True:
            item = await rds.brpop("integration:queue", timeout=5)
            if not item:
                continue
            _, raw = item
            try:
                payload = json.loads(raw)
                work_order_id = payload["work_order_id"]
            except Exception:
                continue
            try:
                work_order_uuid = uuid.UUID(work_order_id)
            except Exception:
                continue

            # Mock webhook: attempt to POST if URL exists; otherwise mark as "sent" in DB
            webhook_url = None
            try:
                webhook_url = getattr(settings, "WEBHOOK_URL", None)
            except Exception:
                webhook_url = None

            async with SessionLocal() as session:
                # mark one queued log as sent/retry
                q = await session.execute(
                    select(IntegrationLog).where(IntegrationLog.related_work_order_id == work_order_uuid).order_by(IntegrationLog.created_at.asc())
                )
                logs = q.scalars().all()
                if not logs:
                    await session.commit()
                    continue

                # only act on generic webhook here; others are "realistic mock"
                wh = next((l for l in logs if l.integration == "generic_webhook"), None)
                if not wh:
                    await session.commit()
                    continue

                try:
                    wh.attempts += 1
                    if webhook_url:
                        await client.post(webhook_url, json=wh.payload)
                    wh.status = "sent"
                    wh.last_error = None
                except Exception as e:
                    wh.status = "retry" if wh.attempts < 3 else "failed"
                    wh.last_error = str(e)
                    if wh.status == "retry":
                        await rds.lpush("integration:queue", raw)
                await session.commit()


def create_app() -> FastAPI:
    app = FastAPI(title="FactoryMind Integration Service", version="0.1.0")

    @app.on_event("startup")
    async def _startup() -> None:
        logging.basicConfig(level=getattr(logging, settings.LOG_LEVEL.upper(), logging.INFO))
        app.state.consumer_task = asyncio.create_task(_consumer_loop())
        app.state.retry_task = asyncio.create_task(_retry_worker())
        log.info("startup complete")

    @app.on_event("shutdown")
    async def _shutdown() -> None:
        for tname in ("consumer_task", "retry_task"):
            t = getattr(app.state, tname, None)
            if t:
                t.cancel()
        log.info("shutdown complete")

    @app.get("/health")
    async def health() -> dict[str, Any]:
        return {"status": "ok"}

    return app


app = create_app()

