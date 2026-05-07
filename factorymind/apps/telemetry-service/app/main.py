from __future__ import annotations

import asyncio
import logging
import random
from dataclasses import dataclass
from datetime import datetime, timezone

import numpy as np
from fastapi import FastAPI
from sqlalchemy import select

from factorymind_shared.config import settings
from factorymind_shared.db.models import Asset, Tenant
from factorymind_shared.db.session import SessionLocal
from factorymind_shared.events.bus import EventBus
from factorymind_shared.events.envelope import EventEnvelope, TelemetryRawPayload
from factorymind_shared.events.topics import TELEMETRY_RAW

log = logging.getLogger("factorymind.telemetry-service")


@dataclass
class AssetSimState:
    vib_base: float
    temp_base: float
    drift_per_min: float
    spike_prob: float
    false_alarm_prob: float
    anomaly_prob: float

    vib_drift: float = 0.0
    temp_drift: float = 0.0
    anomaly_timer: int = 0


def _make_state(asset: Asset) -> AssetSimState:
    if asset.asset_type == "spindle_motor":
        return AssetSimState(vib_base=1.2, temp_base=45.0, drift_per_min=0.018, spike_prob=0.02, false_alarm_prob=0.01, anomaly_prob=0.010)
    if asset.asset_type == "air_compressor":
        return AssetSimState(vib_base=0.9, temp_base=55.0, drift_per_min=0.008, spike_prob=0.012, false_alarm_prob=0.01, anomaly_prob=0.008)
    if asset.asset_type == "conveyor_motor":
        return AssetSimState(vib_base=0.7, temp_base=40.0, drift_per_min=0.006, spike_prob=0.010, false_alarm_prob=0.012, anomaly_prob=0.006)
    return AssetSimState(vib_base=0.6, temp_base=38.0, drift_per_min=0.004, spike_prob=0.008, false_alarm_prob=0.015, anomaly_prob=0.005)


async def _run_simulator() -> None:
    bus = EventBus(client_id="telemetry-service")
    await bus.start()
    try:
        states: dict = {}
        assets: list[Asset] = []

        tick = 0
        while True:
            # Keep trying until seed data exists; startup ordering can vary by service.
            if not assets:
                async with SessionLocal() as session:
                    tq = await session.execute(select(Tenant))
                    tenants = tq.scalars().all()
                    aq = await session.execute(select(Asset))
                    assets = aq.scalars().all()

                if not tenants or not assets:
                    log.warning("seed data not ready yet (tenants=%d, assets=%d); retrying...", len(tenants), len(assets))
                    assets = []
                    await asyncio.sleep(3.0)
                    continue

                states = {a.id: _make_state(a) for a in assets}
                log.info("simulator started for %d assets", len(assets))

            try:
                now = datetime.now(timezone.utc)
                for a in assets:
                    st = states[a.id]
                    st.vib_drift += st.drift_per_min / 60.0
                    st.temp_drift += (st.drift_per_min * 7.0) / 60.0

                    load_factor = float(np.clip(np.random.normal(0.65, 0.12), 0.2, 0.95))
                    rpm = None
                    if a.asset_type in ("spindle_motor", "conveyor_motor"):
                        rpm = float(np.clip(np.random.normal(3200 if a.asset_type == "spindle_motor" else 900, 80), 100, 6000))

                    vib = float(np.clip(np.random.normal(st.vib_base + st.vib_drift, 0.10), 0.1, 10.0))
                    temp = float(np.clip(np.random.normal(st.temp_base + st.temp_drift, 0.6), 10.0, 120.0))

                    # Failure mode: sustained stress event with increasing vibration/temperature
                    if st.anomaly_timer > 0:
                        st.anomaly_timer -= 1
                        vib *= float(np.random.uniform(1.15, 1.45))
                        temp += float(np.random.uniform(2.0, 5.0))
                        load_factor = float(np.clip(load_factor + np.random.uniform(0.05, 0.18), 0.2, 1.0))

                    elif random.random() < st.anomaly_prob:
                        st.anomaly_timer = random.randint(8, 18)
                        vib *= float(np.random.uniform(1.4, 1.8))
                        temp += float(np.random.uniform(3.5, 7.5))
                        load_factor = float(np.clip(load_factor + np.random.uniform(0.08, 0.22), 0.2, 1.0))

                    # sudden spike / transient
                    if random.random() < st.spike_prob:
                        vib *= float(np.random.uniform(1.6, 2.4))
                        temp += float(np.random.uniform(3.0, 8.0))

                    # false alarm: isolated spike then revert
                    if random.random() < st.false_alarm_prob:
                        vib *= float(np.random.uniform(1.8, 2.8))

                    pressure = None
                    if a.asset_type == "air_compressor":
                        pressure = float(np.clip(np.random.normal(620, 12), 500, 750))
                    elif a.asset_type == "coolant_pump":
                        pressure = float(np.clip(np.random.normal(220, 8), 150, 350))

                    mode = "normal"
                    if load_factor > 0.82:
                        mode = "high_load"
                    if load_factor < 0.35:
                        mode = "idle"

                    payload = TelemetryRawPayload(
                        ts=now,
                        vibration_rms=vib,
                        temperature_c=temp,
                        pressure_kpa=pressure,
                        rpm=rpm,
                        load_factor=load_factor,
                        operational_mode=mode,  # type: ignore[arg-type]
                    )

                    env = EventEnvelope(
                        topic=TELEMETRY_RAW,
                        event_type="telemetry.raw",
                        tenant_id=a.tenant_id,
                        plant_id=a.plant_id,
                        asset_id=a.id,
                        source="telemetry-service.simulator",
                        data=payload.model_dump(),
                    )
                    await bus.publish(env)

                tick += 1
                if tick % 30 == 0:
                    log.info("telemetry published ticks=%d", tick)
            except Exception:
                log.exception("simulator loop error")
                await asyncio.sleep(2.0)

            await asyncio.sleep(1.0)
    finally:
        await bus.stop()


def create_app() -> FastAPI:
    app = FastAPI(title="FactoryMind Telemetry Service", version="0.1.0")

    @app.on_event("startup")
    async def _startup() -> None:
        logging.basicConfig(level=getattr(logging, settings.LOG_LEVEL.upper(), logging.INFO))
        app.state.sim_task = asyncio.create_task(_run_simulator())
        log.info("startup complete")

    @app.on_event("shutdown")
    async def _shutdown() -> None:
        t = getattr(app.state, "sim_task", None)
        if t:
            t.cancel()
        log.info("shutdown complete")

    @app.get("/health")
    async def health() -> dict:
        return {"status": "ok"}

    return app


app = create_app()

