from __future__ import annotations

import uuid
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import desc, select
from sqlalchemy.ext.asyncio import AsyncSession

from factorymind_shared.db.models import DecisionRequest, DecisionResult
from factorymind_shared.db.session import get_session
from factorymind_shared.events.bus import EventBus
from factorymind_shared.events.envelope import DecisionRequestPayload, EventEnvelope
from factorymind_shared.events.topics import DECISION_REQUESTS

from ...core.deps import AuthContext, get_auth_context, require_roles
from ..schemas import DecisionTriggerRequest

router = APIRouter()


@router.get("/requests", response_model=list[dict])
async def list_requests(
    ctx: AuthContext = Depends(get_auth_context),
    session: AsyncSession = Depends(get_session),
) -> list[dict]:
    q = await session.execute(
        select(DecisionRequest)
        .where(DecisionRequest.tenant_id == ctx.tenant_id)
        .order_by(desc(DecisionRequest.created_at))
        .limit(200)
    )
    rows = q.scalars().all()
    return [
        {
            "id": str(r.id),
            "asset_id": str(r.asset_id),
            "plant_id": str(r.plant_id),
            "status": r.status,
            "created_at": r.created_at.isoformat(),
            "context": r.context,
        }
        for r in rows
    ]


@router.get("/results", response_model=list[dict])
async def list_results(
    ctx: AuthContext = Depends(get_auth_context),
    session: AsyncSession = Depends(get_session),
) -> list[dict]:
    q = await session.execute(
        select(DecisionResult)
        .where(DecisionResult.tenant_id == ctx.tenant_id)
        .order_by(desc(DecisionResult.created_at))
        .limit(200)
    )
    rows = q.scalars().all()
    return [
        {
            "id": str(r.id),
            "decision_request_id": str(r.decision_request_id),
            "recommended_option_key": r.recommended_option_key,
            "confidence": r.confidence,
            "requires_human_approval": r.requires_human_approval,
            "approved_at": r.approved_at.isoformat() if r.approved_at else None,
            "override_option_key": r.override_option_key,
            "created_at": r.created_at.isoformat(),
            "rationale": r.rationale,
        }
        for r in rows
    ]


@router.post("/trigger", response_model=dict, dependencies=[Depends(require_roles("Admin", "Maintenance Manager", "Operations Head", "Sustainability Officer"))])
async def trigger_decision(
    payload: DecisionTriggerRequest,
    ctx: AuthContext = Depends(get_auth_context),
    session: AsyncSession = Depends(get_session),
) -> dict:
    # Resolve plant_id for the asset
    from factorymind_shared.db.models import Asset

    aq = await session.execute(select(Asset).where(Asset.id == payload.asset_id, Asset.tenant_id == ctx.tenant_id))
    asset = aq.scalar_one_or_none()
    if not asset:
        raise HTTPException(status_code=404, detail="Asset not found")

    # Create a DB-backed request record for auditability
    req = DecisionRequest(
        tenant_id=ctx.tenant_id,
        plant_id=asset.plant_id,
        asset_id=payload.asset_id,
        status="pending",
        context={"triggered_by": str(ctx.user_id), "source": "manual", "policy_mode": payload.policy_mode},
    )
    session.add(req)
    await session.commit()

    bus = EventBus(client_id="api-gateway")
    await bus.start()
    try:
        dr = DecisionRequestPayload(ts=datetime.now(timezone.utc), anomaly_event_id=None, policy_mode=payload.policy_mode)
        env = EventEnvelope(
            topic=DECISION_REQUESTS,
            event_type="decision.requested",
            tenant_id=ctx.tenant_id,
            plant_id=None,
            asset_id=payload.asset_id,
            correlation_id=req.id,
            source="api-gateway",
            data=dr.model_dump(),
        )
        await bus.publish(env)
    finally:
        await bus.stop()

    return {"decision_request_id": str(req.id), "status": "queued"}


@router.post("/results/{result_id}/approve", response_model=dict, dependencies=[Depends(require_roles("Admin", "Maintenance Manager"))])
async def approve_result(
    result_id: uuid.UUID,
    ctx: AuthContext = Depends(get_auth_context),
    session: AsyncSession = Depends(get_session),
) -> dict:
    q = await session.execute(select(DecisionResult).where(DecisionResult.id == result_id, DecisionResult.tenant_id == ctx.tenant_id))
    r = q.scalar_one_or_none()
    if not r:
        raise HTTPException(status_code=404, detail="Decision result not found")
    if r.approved_at:
        return {"status": "already_approved"}
    r.approved_by_user_id = ctx.user_id
    r.approved_at = datetime.now(timezone.utc)
    await session.commit()
    return {"status": "approved"}


@router.post("/results/{result_id}/override", response_model=dict, dependencies=[Depends(require_roles("Admin", "Maintenance Manager"))])
async def override_result(
    result_id: uuid.UUID,
    option_key: str,
    reason: str,
    ctx: AuthContext = Depends(get_auth_context),
    session: AsyncSession = Depends(get_session),
) -> dict:
    q = await session.execute(select(DecisionResult).where(DecisionResult.id == result_id, DecisionResult.tenant_id == ctx.tenant_id))
    r = q.scalar_one_or_none()
    if not r:
        raise HTTPException(status_code=404, detail="Decision result not found")
    r.override_option_key = option_key
    r.override_reason = reason
    r.approved_by_user_id = ctx.user_id
    r.approved_at = datetime.now(timezone.utc)
    await session.commit()
    return {"status": "overridden", "option_key": option_key}

