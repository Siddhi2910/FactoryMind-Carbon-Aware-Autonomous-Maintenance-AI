from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from factorymind_shared.db.models import Plant, Tenant
from factorymind_shared.db.session import get_session

from ...core.deps import AuthContext, get_auth_context
from ..schemas import PlantResponse, TenantResponse

router = APIRouter()


@router.get("/tenants", response_model=list[TenantResponse])
async def list_tenants(session: AsyncSession = Depends(get_session)) -> list[TenantResponse]:
    q = await session.execute(select(Tenant).order_by(Tenant.name.asc()))
    return [TenantResponse(id=t.id, name=t.name, slug=t.slug) for t in q.scalars().all()]


@router.get("/plants", response_model=list[PlantResponse])
async def list_plants(
    ctx: AuthContext = Depends(get_auth_context),
    session: AsyncSession = Depends(get_session),
) -> list[PlantResponse]:
    q = await session.execute(select(Plant).where(Plant.tenant_id == ctx.tenant_id).order_by(Plant.name.asc()))
    return [PlantResponse(id=p.id, name=p.name, location=p.location, grid_region=p.grid_region) for p in q.scalars().all()]

