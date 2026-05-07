from __future__ import annotations

import uuid
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Literal, TypedDict


class Proposal(TypedDict):
    agent: str
    option_adjustments: dict[str, Any]
    notes: str
    confidence: float


class OptionEval(TypedDict):
    option_key: str
    label: str
    carbon_kgco2e: float
    downtime_cost_usd: float
    maintenance_cost_usd: float
    production_impact_score: float
    residual_risk: float
    confidence: float
    weighted_score: float
    breakdown: dict[str, Any]


class DecisionState(TypedDict, total=False):
    tenant_id: uuid.UUID
    plant_id: uuid.UUID
    asset_id: uuid.UUID

    correlation_id: uuid.UUID | None
    causation_id: uuid.UUID | None

    ts: datetime
    policy_mode: str
    weights: dict[str, float]

    shadow: dict[str, Any]
    analyzed: dict[str, Any]

    proposals: list[Proposal]
    agent_messages: list[dict[str, Any]]
    options: list[OptionEval]

    recommended_option_key: str
    recommendation_confidence: float
    rationale: str
    rejected_alternatives: dict[str, Any]

