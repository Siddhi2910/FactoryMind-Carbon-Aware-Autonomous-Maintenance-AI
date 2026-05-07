from __future__ import annotations

import asyncio
import logging
import uuid

from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy.ext.asyncio import AsyncSession

from factorymind_shared.config import settings
from factorymind_shared.db.session import SessionLocal

from .api.router import api_router
from .core.db import init_db
from .core.security import decode_token
from .realtime.consumer import start_event_forwarder
from .realtime.hub import hub
from .seed.demo import seed_demo

log = logging.getLogger("factorymind.api-gateway")


def create_app() -> FastAPI:
    app = FastAPI(title="FactoryMind API Gateway", version="0.1.0")

    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    app.include_router(api_router)

    @app.on_event("startup")
    async def _startup() -> None:
        logging.basicConfig(level=getattr(logging, settings.LOG_LEVEL.upper(), logging.INFO))
        await init_db()
        if settings.DEMO_SEED:
            async with SessionLocal() as session:
                await seed_demo(session)  # idempotent
        # Forward Kafka events to WS/SSE hub
        app.state.forwarder_task = asyncio.create_task(start_event_forwarder())
        log.info("startup complete")

    @app.on_event("shutdown")
    async def _shutdown() -> None:
        t = getattr(app.state, "forwarder_task", None)
        if t:
            t.cancel()
        log.info("shutdown complete")

    @app.websocket("/ws")
    async def ws_endpoint(ws: WebSocket) -> None:
        token = ws.query_params.get("token")
        if not token:
            await ws.close(code=4401)
            return
        try:
            payload = decode_token(token)
            tenant_id = payload["tenant_id"]
            user_id = payload["sub"]
        except Exception:
            await ws.close(code=4401)
            return

        client_id = await hub.connect(ws, tenant_id=uuid.UUID(tenant_id), user_id=uuid.UUID(user_id))
        try:
            while True:
                # Keep-alive; clients can send pings/filters later
                await ws.receive_text()
        except WebSocketDisconnect:
            await hub.disconnect(uuid.UUID(tenant_id), client_id)

    return app


app = create_app()

