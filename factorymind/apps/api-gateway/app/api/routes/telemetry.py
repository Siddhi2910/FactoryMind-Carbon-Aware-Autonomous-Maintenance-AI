from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, Query
from sqlalchemy import desc, select
from sqlalchemy.ext.asyncio import AsyncSession

from factorymind_shared.db.models import Telemetry
from factorymind_shared.db.session import get_session

from ...core.deps import AuthContext, get_auth_context
from ..schemas import TelemetryPoint

router = APIRouter()


@router.get("/recent", response_model=list[TelemetryPoint])
async def recent(
    asset_id: uuid.UUID,
    limit: int = Query(default=200, ge=10, le=2000),
    ctx: AuthContext = Depends(get_auth_context),
    session: AsyncSession = Depends(get_session),
) -> list[TelemetryPoint]:
    q = await session.execute(
        select(Telemetry)
        .where(Telemetry.asset_id == asset_id, Telemetry.tenant_id == ctx.tenant_id)
        .order_by(desc(Telemetry.ts))
        .limit(limit)
    )
    rows = list(reversed(q.scalars().all()))
    return [
        TelemetryPoint(
            ts=t.ts,
            vibration_rms=t.vibration_rms,
            temperature_c=t.temperature_c,
            pressure_kpa=t.pressure_kpa,
            rpm=t.rpm,
            load_factor=t.load_factor,
        )
        for t in rows
    ]

