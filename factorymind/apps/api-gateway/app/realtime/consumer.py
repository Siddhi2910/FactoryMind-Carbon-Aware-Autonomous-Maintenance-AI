from __future__ import annotations

import asyncio
import json
from typing import Any

from factorymind_shared.events.bus import consume
from factorymind_shared.events.envelope import EventEnvelope
from factorymind_shared.events.topics import (
    ANOMALY_EVENTS,
    COMPLIANCE_EVENTS,
    DECISION_RESULTS,
    TELEMETRY_ANALYZED,
    WORKORDERS_CREATED,
)

from ..core.redis_client import get_redis
from .hub import hub


async def _handler(env: EventEnvelope) -> asyncio.Future:
    async def _do() -> None:
        # Cache updated digital carbon shadow if provided
        if env.data and isinstance(env.data, dict) and "shadow" in env.data and env.asset_id and env.tenant_id:
            r = get_redis()
            key = f"shadow:{env.tenant_id}:{env.asset_id}"
            await r.set(
                key,
                json.dumps(
                    {
                        "tenant_id": str(env.tenant_id),
                        "plant_id": str(env.plant_id) if env.plant_id else None,
                        "asset_id": str(env.asset_id),
                        "ts": env.ts.isoformat(),
                        "shadow": env.data.get("shadow"),
                    }
                ),
                ex=60 * 30,
            )

        await hub.broadcast(
            env.tenant_id,
            {
                "topic": env.topic,
                "event_type": env.event_type,
                "ts": env.ts.isoformat(),
                "tenant_id": str(env.tenant_id),
                "plant_id": str(env.plant_id) if env.plant_id else None,
                "asset_id": str(env.asset_id) if env.asset_id else None,
                "correlation_id": str(env.correlation_id) if env.correlation_id else None,
                "data": env.data,
            },
        )

    return asyncio.ensure_future(_do())


async def start_event_forwarder() -> None:
    await consume(
        group_id="api-gateway-forwarder",
        topics=[TELEMETRY_ANALYZED, ANOMALY_EVENTS, DECISION_RESULTS, WORKORDERS_CREATED, COMPLIANCE_EVENTS],
        handler=_handler,
        client_id="api-gateway-forwarder",
        concurrency=32,
    )

