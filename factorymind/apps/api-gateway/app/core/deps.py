from __future__ import annotations

import uuid
from dataclasses import dataclass

from fastapi import Depends, HTTPException
from fastapi.security import OAuth2PasswordBearer
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from factorymind_shared.db.models import User
from factorymind_shared.db.session import get_session

from .security import decode_token

oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/auth/login")


@dataclass(frozen=True)
class AuthContext:
    user_id: uuid.UUID
    tenant_id: uuid.UUID
    role: str


async def get_auth_context(token: str = Depends(oauth2_scheme)) -> AuthContext:
    try:
        payload = decode_token(token)
        return AuthContext(
            user_id=uuid.UUID(payload["sub"]),
            tenant_id=uuid.UUID(payload["tenant_id"]),
            role=str(payload["role"]),
        )
    except Exception:
        raise HTTPException(status_code=401, detail="Invalid authentication")


async def get_current_user(
    ctx: AuthContext = Depends(get_auth_context),
    session: AsyncSession = Depends(get_session),
) -> User:
    q = await session.execute(select(User).where(User.id == ctx.user_id, User.tenant_id == ctx.tenant_id))
    user = q.scalar_one_or_none()
    if not user or not user.is_active:
        raise HTTPException(status_code=401, detail="User inactive or not found")
    return user


def require_roles(*roles: str):
    async def _guard(ctx: AuthContext = Depends(get_auth_context)) -> AuthContext:
        if ctx.role not in roles:
            raise HTTPException(status_code=403, detail="Insufficient permissions")
        return ctx

    return _guard

