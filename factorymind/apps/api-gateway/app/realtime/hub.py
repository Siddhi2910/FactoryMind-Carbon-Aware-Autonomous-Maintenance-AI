from __future__ import annotations

import asyncio
import json
import uuid
from collections import defaultdict
from dataclasses import dataclass
from typing import Any

from fastapi import WebSocket


@dataclass
class ClientConn:
    websocket: WebSocket
    tenant_id: uuid.UUID
    user_id: uuid.UUID


class RealtimeHub:
    def __init__(self) -> None:
        self._lock = asyncio.Lock()
        self._clients_by_tenant: dict[uuid.UUID, dict[str, ClientConn]] = defaultdict(dict)

    async def connect(self, ws: WebSocket, *, tenant_id: uuid.UUID, user_id: uuid.UUID) -> str:
        await ws.accept()
        client_id = str(uuid.uuid4())
        async with self._lock:
            self._clients_by_tenant[tenant_id][client_id] = ClientConn(ws, tenant_id, user_id)
        return client_id

    async def disconnect(self, tenant_id: uuid.UUID, client_id: str) -> None:
        async with self._lock:
            self._clients_by_tenant.get(tenant_id, {}).pop(client_id, None)

    async def broadcast(self, tenant_id: uuid.UUID, payload: dict[str, Any]) -> None:
        msg = json.dumps(payload, separators=(",", ":"))
        async with self._lock:
            clients = list(self._clients_by_tenant.get(tenant_id, {}).values())
        if not clients:
            return
        coros = []
        for c in clients:
            coros.append(self._safe_send(c.websocket, msg))
        await asyncio.gather(*coros)

    async def _safe_send(self, ws: WebSocket, msg: str) -> None:
        try:
            await ws.send_text(msg)
        except Exception:
            # Drop errors; caller should tolerate churn.
            pass


hub = RealtimeHub()

