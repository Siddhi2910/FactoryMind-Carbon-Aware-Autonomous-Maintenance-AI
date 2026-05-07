from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, Field


class EventEnvelope(BaseModel):
    topic: str
    event_type: str
    event_id: uuid.UUID = Field(default_factory=uuid.uuid4)
    ts: datetime = Field(default_factory=lambda: datetime.utcnow())

    tenant_id: uuid.UUID
    plant_id: uuid.UUID | None = None
    asset_id: uuid.UUID | None = None

    correlation_id: uuid.UUID | None = None
    causation_id: uuid.UUID | None = None
    source: str = "unknown"

    data: dict[str, Any] = Field(default_factory=dict)


class HealthClass(str):
    pass


class TelemetryRawPayload(BaseModel):
    ts: datetime
    vibration_rms: float
    temperature_c: float
    pressure_kpa: float | None = None
    rpm: float | None = None
    load_factor: float = 0.6
    operational_mode: Literal["idle", "normal", "high_load"] = "normal"


class TelemetryAnalyzedPayload(BaseModel):
    ts: datetime
    anomaly_score: float
    health_class: Literal["healthy", "watch", "warning", "critical"]
    failure_risk: float
    urgency: Literal["low", "medium", "high", "critical"]
    tta_hours: float
    features: dict[str, Any] = Field(default_factory=dict)


class DecisionRequestPayload(BaseModel):
    ts: datetime
    anomaly_event_id: uuid.UUID | None = None
    policy_mode: Literal["production_first", "balanced", "sustainability_first", "safety_critical"] = "balanced"
    weights: dict[str, float] = Field(default_factory=dict)
    context: dict[str, Any] = Field(default_factory=dict)


class DecisionResultPayload(BaseModel):
    ts: datetime
    decision_request_id: uuid.UUID
    recommended_option_key: str
    confidence: float
    options: list[dict[str, Any]]
    rationale: str
    requires_human_approval: bool = True

