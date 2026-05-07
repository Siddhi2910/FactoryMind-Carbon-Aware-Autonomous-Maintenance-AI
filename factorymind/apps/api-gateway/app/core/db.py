from __future__ import annotations

from factorymind_shared.db.base import Base
from factorymind_shared.db.session import engine

# Ensure models are imported so metadata is populated
from factorymind_shared.db import models as _models  # noqa: F401


async def init_db() -> None:
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

