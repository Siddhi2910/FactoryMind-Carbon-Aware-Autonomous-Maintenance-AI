from __future__ import annotations

import json
import uuid
from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import desc, select
from sqlalchemy.ext.asyncio import AsyncSession

from factorymind_shared.db.models import AnomalyEvent, Asset, DigitalCarbonShadowSnapshot
from factorymind_shared.db.session import get_session

from ...core.deps import AuthContext, get_auth_context
from ...core.redis_client import get_redis
from ..schemas import AnomalySummary, AssetResponse, DigitalCarbonShadow

router = APIRouter()


@router.get("", response_model=list[AssetResponse])
async def list_assets(
    plant_id: uuid.UUID | None = Query(default=None),
    ctx: AuthContext = Depends(get_auth_context),
    session: AsyncSession = Depends(get_session),
) -> list[AssetResponse]:
    stmt = select(Asset).where(Asset.tenant_id == ctx.tenant_id)
    if plant_id:
        stmt = stmt.where(Asset.plant_id == plant_id)
    q = await session.execute(stmt.order_by(Asset.name.asc()))
    return [
        AssetResponse(
            id=a.id,
            plant_id=a.plant_id,
            name=a.name,
            asset_type=a.asset_type,
            criticality=a.criticality,
            rated_power_kw=a.rated_power_kw,
            metadata=a.asset_metadata or {},
        )
        for a in q.scalars().all()
    ]


@router.get("/{asset_id}", response_model=AssetResponse)
async def get_asset(
    asset_id: uuid.UUID,
    ctx: AuthContext = Depends(get_auth_context),
    session: AsyncSession = Depends(get_session),
) -> AssetResponse:
    q = await session.execute(select(Asset).where(Asset.id == asset_id, Asset.tenant_id == ctx.tenant_id))
    a = q.scalar_one_or_none()
    if not a:
        raise HTTPException(status_code=404, detail="Asset not found")
    return AssetResponse(
        id=a.id,
        plant_id=a.plant_id,
        name=a.name,
        asset_type=a.asset_type,
        criticality=a.criticality,
        rated_power_kw=a.rated_power_kw,
        metadata=a.asset_metadata or {},
    )


@router.get("/{asset_id}/latest-anomaly", response_model=AnomalySummary | None)
async def latest_anomaly(
    asset_id: uuid.UUID,
    ctx: AuthContext = Depends(get_auth_context),
    session: AsyncSession = Depends(get_session),
) -> AnomalySummary | None:
    q = await session.execute(
        select(AnomalyEvent)
        .where(AnomalyEvent.asset_id == asset_id, AnomalyEvent.tenant_id == ctx.tenant_id)
        .order_by(desc(AnomalyEvent.ts))
        .limit(1)
    )
    e = q.scalar_one_or_none()
    if not e:
        return None
    return AnomalySummary(
        ts=e.ts,
        anomaly_score=e.anomaly_score,
        health_class=e.health_class,  # type: ignore[arg-type]
        failure_risk=e.failure_risk,
        urgency=e.urgency,  # type: ignore[arg-type]
        tta_hours=e.tta_hours,
    )


@router.get("/{asset_id}/shadow", response_model=DigitalCarbonShadow | None)
async def get_shadow(
    asset_id: uuid.UUID,
    ctx: AuthContext = Depends(get_auth_context),
    session: AsyncSession = Depends(get_session),
) -> DigitalCarbonShadow | None:
    r = get_redis()
    key = f"shadow:{ctx.tenant_id}:{asset_id}"
    raw = await r.get(key)
    if raw:
        payload = json.loads(raw)
        return DigitalCarbonShadow(
            tenant_id=uuid.UUID(payload["tenant_id"]),
            plant_id=uuid.UUID(payload["plant_id"]),
            asset_id=uuid.UUID(payload["asset_id"]),
            ts=datetime.fromisoformat(payload["ts"]),
            shadow=payload["shadow"],
        )

    # fallback: last persisted snapshot
    q = await session.execute(
        select(DigitalCarbonShadowSnapshot)
        .where(DigitalCarbonShadowSnapshot.asset_id == asset_id, DigitalCarbonShadowSnapshot.tenant_id == ctx.tenant_id)
        .order_by(desc(DigitalCarbonShadowSnapshot.ts))
        .limit(1)
    )
    snap = q.scalar_one_or_none()
    if not snap:
        return None
    return DigitalCarbonShadow(tenant_id=snap.tenant_id, plant_id=snap.plant_id, asset_id=snap.asset_id, ts=snap.ts, shadow=snap.shadow)

