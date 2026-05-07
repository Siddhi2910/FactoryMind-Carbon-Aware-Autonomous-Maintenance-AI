from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from factorymind_shared.db.models import Tenant, User
from factorymind_shared.db.session import get_session

from ...core.deps import get_current_user
from ...core.security import create_access_token, verify_password
from ..schemas import LoginRequest, MeResponse, TokenResponse

router = APIRouter()


@router.post("/login", response_model=TokenResponse)
async def login(payload: LoginRequest, session: AsyncSession = Depends(get_session)) -> TokenResponse:
    t = await session.execute(select(Tenant).where(Tenant.slug == payload.tenant_slug))
    tenant = t.scalar_one_or_none()
    if not tenant:
        raise HTTPException(status_code=401, detail="Invalid credentials")

    q = await session.execute(select(User).where(User.tenant_id == tenant.id, User.email == payload.email))
    user = q.scalar_one_or_none()
    if not user or not user.is_active or not verify_password(payload.password, user.password_hash):
        raise HTTPException(status_code=401, detail="Invalid credentials")

    token = create_access_token(sub=str(user.id), tenant_id=str(user.tenant_id), role=user.role)
    return TokenResponse(access_token=token)


@router.get("/me", response_model=MeResponse)
async def me(user: User = Depends(get_current_user)) -> MeResponse:
    return MeResponse(id=user.id, tenant_id=user.tenant_id, email=user.email, name=user.name, role=user.role)

