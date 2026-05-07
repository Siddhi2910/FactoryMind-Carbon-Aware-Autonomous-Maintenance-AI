from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import desc, select
from sqlalchemy.ext.asyncio import AsyncSession

from factorymind_shared.db.models import ComplianceReport
from factorymind_shared.db.session import get_session

from ...core.deps import AuthContext, get_auth_context

router = APIRouter()


@router.get("/compliance", response_model=list[dict])
async def list_compliance_reports(
    ctx: AuthContext = Depends(get_auth_context),
    session: AsyncSession = Depends(get_session),
) -> list[dict]:
    q = await session.execute(
        select(ComplianceReport).where(ComplianceReport.tenant_id == ctx.tenant_id).order_by(desc(ComplianceReport.created_at)).limit(200)
    )
    return [
        {"id": str(r.id), "decision_result_id": str(r.decision_result_id), "title": r.title, "created_at": r.created_at.isoformat()}
        for r in q.scalars().all()
    ]


@router.get("/compliance/{decision_result_id}", response_model=dict)
async def get_compliance_report(
    decision_result_id: uuid.UUID,
    ctx: AuthContext = Depends(get_auth_context),
    session: AsyncSession = Depends(get_session),
) -> dict:
    q = await session.execute(
        select(ComplianceReport).where(ComplianceReport.tenant_id == ctx.tenant_id, ComplianceReport.decision_result_id == decision_result_id)
    )
    r = q.scalar_one_or_none()
    if not r:
        raise HTTPException(status_code=404, detail="Compliance report not found")
    return {
        "id": str(r.id),
        "decision_result_id": str(r.decision_result_id),
        "title": r.title,
        "created_at": r.created_at.isoformat(),
        "content_json": r.content_json,
        "content_markdown": r.content_markdown,
    }

