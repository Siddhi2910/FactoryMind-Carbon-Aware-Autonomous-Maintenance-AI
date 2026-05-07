from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import desc, select
from sqlalchemy.ext.asyncio import AsyncSession

from factorymind_shared.db.models import WorkOrder
from factorymind_shared.db.session import get_session

from ...core.deps import AuthContext, get_auth_context, require_roles
from ..schemas import WorkOrderResponse

router = APIRouter()


@router.get("", response_model=list[WorkOrderResponse])
async def list_workorders(
    ctx: AuthContext = Depends(get_auth_context),
    session: AsyncSession = Depends(get_session),
) -> list[WorkOrderResponse]:
    q = await session.execute(
        select(WorkOrder).where(WorkOrder.tenant_id == ctx.tenant_id).order_by(desc(WorkOrder.created_at)).limit(200)
    )
    return [
        WorkOrderResponse(
            id=w.id,
            asset_id=w.asset_id,
            plant_id=w.plant_id,
            status=w.status,
            priority=w.priority,
            summary=w.summary,
            scheduled_for=w.scheduled_for,
            created_at=w.created_at,
        )
        for w in q.scalars().all()
    ]


@router.post("/{work_order_id}/dispatch", response_model=dict, dependencies=[Depends(require_roles("Admin", "Maintenance Manager"))])
async def dispatch_workorder(
    work_order_id: uuid.UUID,
    ctx: AuthContext = Depends(get_auth_context),
    session: AsyncSession = Depends(get_session),
) -> dict:
    q = await session.execute(select(WorkOrder).where(WorkOrder.id == work_order_id, WorkOrder.tenant_id == ctx.tenant_id))
    w = q.scalar_one_or_none()
    if not w:
        raise HTTPException(status_code=404, detail="Work order not found")
    if w.status not in ("draft", "approved"):
        raise HTTPException(status_code=400, detail=f"Cannot dispatch from status={w.status}")
    w.status = "dispatched"
    await session.commit()
    return {"status": "dispatched"}

