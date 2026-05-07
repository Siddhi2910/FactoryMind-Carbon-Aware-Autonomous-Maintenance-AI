from __future__ import annotations

import logging
from typing import Any

from fastapi import FastAPI, Query
from pydantic import BaseModel

from factorymind_shared.config import settings


GRID_INTENSITY = {
    "US-MIDWEST": 0.52,
    "US-WEST": 0.32,
    "EU-DE": 0.41,
    "EU-FR": 0.08,
}


class CarbonEstimateRequest(BaseModel):
    grid_region: str = "US-MIDWEST"
    energy_kwh: float
    logistics_kgco2e: float = 0.0
    repair_kgco2e: float = 0.0
    emergency_multiplier: float = 1.0


class CarbonEstimateResponse(BaseModel):
    kgco2e: float
    components: dict[str, float]


def create_app() -> FastAPI:
    app = FastAPI(title="FactoryMind Carbon Service", version="0.1.0")

    @app.on_event("startup")
    async def _startup() -> None:
        logging.basicConfig(level=getattr(logging, settings.LOG_LEVEL.upper(), logging.INFO))

    @app.get("/grid-intensity", response_model=dict)
    async def grid_intensity(region: str = Query(default="US-MIDWEST")) -> dict[str, Any]:
        return {"region": region, "kgco2e_per_kwh": GRID_INTENSITY.get(region, 0.50)}

    @app.post("/estimate", response_model=CarbonEstimateResponse)
    async def estimate(payload: CarbonEstimateRequest) -> CarbonEstimateResponse:
        gi = GRID_INTENSITY.get(payload.grid_region, 0.50)
        energy = payload.energy_kwh * gi
        base = (energy + payload.logistics_kgco2e + payload.repair_kgco2e) * max(0.5, payload.emergency_multiplier)
        return CarbonEstimateResponse(
            kgco2e=float(base),
            components={"energy": float(energy), "logistics": float(payload.logistics_kgco2e), "repair": float(payload.repair_kgco2e), "grid_intensity": float(gi)},
        )

    @app.get("/health")
    async def health() -> dict[str, Any]:
        return {"status": "ok"}

    return app


app = create_app()

