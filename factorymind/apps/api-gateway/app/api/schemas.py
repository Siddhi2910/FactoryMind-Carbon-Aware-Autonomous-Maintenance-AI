from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, Field


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"


class LoginRequest(BaseModel):
    tenant_slug: str
    email: str
    password: str


class MeResponse(BaseModel):
    id: uuid.UUID
    tenant_id: uuid.UUID
    email: str
    name: str
    role: str


class TenantResponse(BaseModel):
    id: uuid.UUID
    name: str
    slug: str


class PlantResponse(BaseModel):
    id: uuid.UUID
    name: str
    location: str
    grid_region: str


class AssetResponse(BaseModel):
    id: uuid.UUID
    plant_id: uuid.UUID
    name: str
    asset_type: str
    criticality: int
    rated_power_kw: float
    metadata: dict[str, Any] = Field(default_factory=dict)


class TelemetryPoint(BaseModel):
    ts: datetime
    vibration_rms: float
    temperature_c: float
    pressure_kpa: float | None = None
    rpm: float | None = None
    load_factor: float


class AnomalySummary(BaseModel):
    ts: datetime
    anomaly_score: float
    health_class: Literal["healthy", "watch", "warning", "critical"]
    failure_risk: float
    urgency: Literal["low", "medium", "high", "critical"]
    tta_hours: float


class DigitalCarbonShadow(BaseModel):
    tenant_id: uuid.UUID
    plant_id: uuid.UUID
    asset_id: uuid.UUID
    ts: datetime
    shadow: dict[str, Any]


class PolicyProfileResponse(BaseModel):
    id: uuid.UUID
    name: str
    mode: str
    weights: dict[str, Any]
    thresholds: dict[str, Any]


class PolicyUpdateRequest(BaseModel):
    mode: str
    weights: dict[str, float]
    thresholds: dict[str, Any] = Field(default_factory=dict)


class DecisionTriggerRequest(BaseModel):
    asset_id: uuid.UUID
    policy_mode: str = "balanced"


class WorkOrderResponse(BaseModel):
    id: uuid.UUID
    asset_id: uuid.UUID
    plant_id: uuid.UUID
    status: str
    priority: str
    summary: str
    scheduled_for: datetime | None = None
    created_at: datetime

