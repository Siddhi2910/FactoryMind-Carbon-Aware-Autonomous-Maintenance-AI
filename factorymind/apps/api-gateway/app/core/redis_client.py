from __future__ import annotations

import redis.asyncio as redis

from factorymind_shared.config import settings


def get_redis() -> redis.Redis:
    return redis.from_url(settings.redis_dsn, decode_responses=True)

