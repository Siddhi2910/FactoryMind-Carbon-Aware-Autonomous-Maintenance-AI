from __future__ import annotations

import asyncio
import json
import logging
from datetime import datetime, timezone
from typing import Any

import numpy as np
import redis.asyncio as redis
from fastapi import FastAPI
from sqlalchemy import select
from sqlalchemy.orm import selectinload

from factorymind_shared.config import settings
from factorymind_shared.db.models import AnomalyEvent, Asset, DigitalCarbonShadowSnapshot, Telemetry
from factorymind_shared.db.session import SessionLocal
from factorymind_shared.events.bus import EventBus, consume
from factorymind_shared.events.envelope import EventEnvelope, TelemetryAnalyzedPayload, TelemetryRawPayload
from factorymind_shared.events.topics import ANOMALY_EVENTS, DECISION_REQUESTS, TELEMETRY_ANALYZED, TELEMETRY_RAW

from .engine.hybrid import HybridDetector

log = logging.getLogger("factorymind.detection-service")

bus = EventBus(client_id="detection-service")


def _redis() -> redis.Redis:
    return redis.from_url(settings.redis_dsn, decode_responses=True)


class DetectorRegistry:
    def __init__(self) -> None:
        self._detectors: dict[str, HybridDetector] = {}

    def get(self, asset_id: str) -> HybridDetector:
        d = self._detectors.get(asset_id)
        if not d:
            d = HybridDetector()
            self._detectors[asset_id] = d
        return d


registry = DetectorRegistry()


async def _handle(env: EventEnvelope) -> asyncio.Future:
    async def _do() -> None:
        if not env.asset_id or not env.plant_id:
            return

        raw = TelemetryRawPayload.model_validate(env.data)
        x = np.array(
            [
                float(raw.vibration_rms),
                float(raw.temperature_c),
                float(raw.load_factor),
                float(raw.pressure_kpa) if raw.pressure_kpa is not None else np.nan,
            ],
            dtype=float,
        )
        det = registry.get(str(env.asset_id))
        res = det.update(x)

        # Enrich risk with asset factors (criticality, maintenance overdue)
        async with SessionLocal() as session:
            aq = await session.execute(select(Asset).options(selectinload(Asset.plant)).where(Asset.id == env.asset_id))
            asset = aq.scalar_one_or_none()
            if not asset:
                return

            overdue_factor = 0.0
            if asset.last_maintenance_at:
                delta_days = (raw.ts - asset.last_maintenance_at).total_seconds() / 86400.0
                overdue_factor = float(max(0.0, (delta_days - asset.maintenance_interval_days) / max(1.0, asset.maintenance_interval_days)))

            crit_factor = float(np.clip((asset.criticality - 1) / 4.0, 0.0, 1.0))
            risk = float(np.clip(res.failure_risk + 0.10 * overdue_factor + 0.08 * crit_factor, 0.0, 1.0))

            # Persist telemetry
            session.add(
                Telemetry(
                    tenant_id=env.tenant_id,
                    plant_id=env.plant_id,
                    asset_id=env.asset_id,
                    ts=raw.ts,
                    vibration_rms=raw.vibration_rms,
                    temperature_c=raw.temperature_c,
                    pressure_kpa=raw.pressure_kpa,
                    rpm=raw.rpm,
                    load_factor=raw.load_factor,
                    raw=env.data,
                )
            )

            # Persist anomaly event if not healthy
            anomaly_row: AnomalyEvent | None = None
            if res.health_class != "healthy":
                anomaly_row = AnomalyEvent(
                    tenant_id=env.tenant_id,
                    plant_id=env.plant_id,
                    asset_id=env.asset_id,
                    ts=raw.ts,
                    anomaly_score=res.anomaly_score,
                    health_class=res.health_class,
                    failure_risk=risk,
                    urgency=res.urgency,
                    tta_hours=res.tta_hours,
                    features={**res.features, "overdue_factor": overdue_factor, "criticality": asset.criticality},
                )
                session.add(anomaly_row)

            shadow = {
                "asset": {
                    "id": str(asset.id),
                    "name": asset.name,
                    "type": asset.asset_type,
                    "criticality": asset.criticality,
                    "rated_power_kw": asset.rated_power_kw,
                    "plant_id": str(asset.plant_id),
                },
                "latest_telemetry": env.data,
                "anomaly_score": res.anomaly_score,
                "health_class": res.health_class,
                "failure_risk": risk,
                "urgency": res.urgency,
                "tta_hours": res.tta_hours,
                "operational_mode": raw.operational_mode,
                "energy_intensity_kw_est": float(asset.rated_power_kw * raw.load_factor),
                "maintenance_summary": {
                    "last_maintenance_at": asset.last_maintenance_at.isoformat() if asset.last_maintenance_at else None,
                    "interval_days": asset.maintenance_interval_days,
                    "overdue_factor": overdue_factor,
                },
                "production_criticality": asset.criticality,
                "carbon_context": {
                    "grid_region": asset.plant.grid_region if asset.plant else "US-MIDWEST",
                    "estimated_intensity_gco2_per_kwh": 420.0,
                },
                "decision_options": [],
                "agent_discussion_summary": "",
                "recommendation": None,
                "recommendation_confidence": None,
            }

            # Persist a lightweight detection-era carbon shadow snapshot for recent state
            session.add(
                DigitalCarbonShadowSnapshot(
                    tenant_id=env.tenant_id,
                    plant_id=env.plant_id,
                    asset_id=env.asset_id,
                    ts=raw.ts,
                    shadow=shadow,
                )
            )

            await session.commit()

            r = _redis()
            await r.set(
                f"shadow:{env.tenant_id}:{env.asset_id}",
                json.dumps(
                    {
                        "tenant_id": str(env.tenant_id),
                        "plant_id": str(env.plant_id),
                        "asset_id": str(env.asset_id),
                        "ts": raw.ts.isoformat(),
                        "shadow": shadow,
                    }
                ),
                ex=60 * 30,
            )

        analyzed = TelemetryAnalyzedPayload(
            ts=raw.ts,
            anomaly_score=res.anomaly_score,
            health_class=res.health_class,  # type: ignore[arg-type]
            failure_risk=risk,
            urgency=res.urgency,  # type: ignore[arg-type]
            tta_hours=res.tta_hours,
            features=res.features,
        )

        try:
            await bus.publish(
                EventEnvelope(
                    topic=TELEMETRY_ANALYZED,
                    event_type="telemetry.analyzed",
                    tenant_id=env.tenant_id,
                    plant_id=env.plant_id,
                    asset_id=env.asset_id,
                    correlation_id=env.event_id,
                    causation_id=env.event_id,
                    source="detection-service",
                    data={**analyzed.model_dump(), "shadow": shadow},
                )
            )

            if res.health_class != "healthy":
                await bus.publish(
                    EventEnvelope(
                        topic=ANOMALY_EVENTS,
                        event_type="anomaly.detected",
                        tenant_id=env.tenant_id,
                        plant_id=env.plant_id,
                        asset_id=env.asset_id,
                        correlation_id=env.event_id,
                        causation_id=env.event_id,
                        source="detection-service",
                        data={**analyzed.model_dump(), "shadow": shadow},
                    )
                )

            if risk >= 0.70 or res.urgency in ("high", "critical"):
                await bus.publish(
                    EventEnvelope(
                        topic=DECISION_REQUESTS,
                        event_type="decision.requested",
                        tenant_id=env.tenant_id,
                        plant_id=env.plant_id,
                        asset_id=env.asset_id,
                        correlation_id=env.event_id,
                        causation_id=env.event_id,
                        source="detection-service",
                        data={
                            "ts": datetime.now(timezone.utc).isoformat(),
                            "anomaly_event_id": str(anomaly_row.id) if anomaly_row else None,
                            "policy_mode": settings.POLICY_MODE,
                            "weights": {
                                "risk": settings.WEIGHT_RISK,
                                "carbon": settings.WEIGHT_CARBON,
                                "downtime": settings.WEIGHT_DOWNTIME,
                                "cost": settings.WEIGHT_COST,
                            },
                            "context": {
                                "trigger": "auto",
                                "health_class": res.health_class,
                                "failure_risk": risk,
                                "urgency": res.urgency,
                            },
                        },
                    )
                )
        except Exception:
            log.exception("failed to publish detection events")

    return asyncio.ensure_future(_do())


async def _start_consumer() -> None:
    await consume(
        group_id="detection-service",
        topics=[TELEMETRY_RAW],
        handler=_handle,
        client_id="detection-service",
        concurrency=64,
    )


def create_app() -> FastAPI:
    app = FastAPI(title="FactoryMind Detection Service", version="0.1.0")

    @app.on_event("startup")
    async def _startup() -> None:
        logging.basicConfig(level=getattr(logging, settings.LOG_LEVEL.upper(), logging.INFO))
        await bus.start()
        app.state.consumer_task = asyncio.create_task(_start_consumer())
        log.info("startup complete")

    @app.on_event("shutdown")
    async def _shutdown() -> None:
        t = getattr(app.state, "consumer_task", None)
        if t:
            t.cancel()
        await bus.stop()
        log.info("shutdown complete")

    @app.get("/health")
    async def health() -> dict[str, Any]:
        return {"status": "ok"}

    return app


app = create_app()

