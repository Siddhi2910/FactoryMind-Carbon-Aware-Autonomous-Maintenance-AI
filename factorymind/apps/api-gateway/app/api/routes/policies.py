from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from factorymind_shared.db.models import PolicyProfile
from factorymind_shared.db.session import get_session

from ...core.deps import AuthContext, get_auth_context, require_roles
from ..schemas import PolicyProfileResponse, PolicyUpdateRequest

router = APIRouter()


@router.get("/current", response_model=PolicyProfileResponse)
async def get_current_policy(
    ctx: AuthContext = Depends(get_auth_context),
    session: AsyncSession = Depends(get_session),
) -> PolicyProfileResponse:
    q = await session.execute(select(PolicyProfile).where(PolicyProfile.tenant_id == ctx.tenant_id).order_by(PolicyProfile.created_at.asc()).limit(1))
    p = q.scalar_one_or_none()
    if not p:
        raise HTTPException(status_code=404, detail="No policy profile found")
    return PolicyProfileResponse(id=p.id, name=p.name, mode=p.mode, weights=p.weights, thresholds=p.thresholds)


@router.put("/current", response_model=PolicyProfileResponse, dependencies=[Depends(require_roles("Admin", "Sustainability Officer", "Operations Head", "Maintenance Manager"))])
async def update_current_policy(
    payload: PolicyUpdateRequest,
    ctx: AuthContext = Depends(get_auth_context),
    session: AsyncSession = Depends(get_session),
) -> PolicyProfileResponse:
    q = await session.execute(select(PolicyProfile).where(PolicyProfile.tenant_id == ctx.tenant_id).order_by(PolicyProfile.created_at.asc()).limit(1))
    p = q.scalar_one_or_none()
    if not p:
        raise HTTPException(status_code=404, detail="No policy profile found")
    p.mode = payload.mode
    p.weights = payload.weights
    p.thresholds = payload.thresholds
    await session.commit()
    return PolicyProfileResponse(id=p.id, name=p.name, mode=p.mode, weights=p.weights, thresholds=p.thresholds)

