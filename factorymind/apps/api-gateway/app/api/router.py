from __future__ import annotations

from fastapi import APIRouter

from .routes import assets, auth, decisions, org, policies, reports, telemetry, workorders

api_router = APIRouter()

api_router.include_router(auth.router, prefix="/auth", tags=["auth"])
api_router.include_router(org.router, prefix="/org", tags=["org"])
api_router.include_router(assets.router, prefix="/assets", tags=["assets"])
api_router.include_router(telemetry.router, prefix="/telemetry", tags=["telemetry"])
api_router.include_router(decisions.router, prefix="/decisions", tags=["decisions"])
api_router.include_router(workorders.router, prefix="/workorders", tags=["workorders"])
api_router.include_router(reports.router, prefix="/reports", tags=["reports"])
api_router.include_router(policies.router, prefix="/policies", tags=["policies"])

