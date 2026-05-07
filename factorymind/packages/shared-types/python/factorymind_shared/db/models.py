from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any

from sqlalchemy import (
    JSON,
    Boolean,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .base import Base, TimestampedMixin, UUIDPrimaryKeyMixin


class Tenant(Base, UUIDPrimaryKeyMixin, TimestampedMixin):
    __tablename__ = "tenants"

    name: Mapped[str] = mapped_column(String(200), nullable=False, unique=True)
    slug: Mapped[str] = mapped_column(String(64), nullable=False, unique=True)


class User(Base, UUIDPrimaryKeyMixin, TimestampedMixin):
    __tablename__ = "users"

    tenant_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("tenants.id"), nullable=False, index=True)
    email: Mapped[str] = mapped_column(String(255), nullable=False)
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    role: Mapped[str] = mapped_column(String(64), nullable=False)  # Admin / Maintenance Manager / Sustainability Officer / Operations Head
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    tenant: Mapped["Tenant"] = relationship()

    __table_args__ = (UniqueConstraint("tenant_id", "email", name="uq_users_tenant_email"),)


class Plant(Base, UUIDPrimaryKeyMixin, TimestampedMixin):
    __tablename__ = "plants"

    tenant_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("tenants.id"), nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    location: Mapped[str] = mapped_column(String(200), nullable=False)
    grid_region: Mapped[str] = mapped_column(String(64), nullable=False, default="US-MIDWEST")

    tenant: Mapped["Tenant"] = relationship()

    __table_args__ = (UniqueConstraint("tenant_id", "name", name="uq_plants_tenant_name"),)


class Asset(Base, UUIDPrimaryKeyMixin, TimestampedMixin):
    __tablename__ = "assets"

    tenant_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("tenants.id"), nullable=False, index=True)
    plant_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("plants.id"), nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    asset_type: Mapped[str] = mapped_column(String(64), nullable=False)  # spindle_motor, conveyor_motor, air_compressor, coolant_pump
    criticality: Mapped[int] = mapped_column(Integer, nullable=False, default=3)  # 1..5
    rated_power_kw: Mapped[float] = mapped_column(Float, nullable=False, default=5.0)
    asset_metadata: Mapped[dict[str, Any]] = mapped_column("metadata", JSON, default=dict, nullable=False)
    last_maintenance_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    maintenance_interval_days: Mapped[int] = mapped_column(Integer, nullable=False, default=90)

    tenant: Mapped["Tenant"] = relationship()
    plant: Mapped["Plant"] = relationship()

    __table_args__ = (
        UniqueConstraint("tenant_id", "plant_id", "name", name="uq_assets_tenant_plant_name"),
        Index("ix_assets_tenant_plant", "tenant_id", "plant_id"),
    )


class Telemetry(Base, UUIDPrimaryKeyMixin, TimestampedMixin):
    __tablename__ = "telemetry"

    tenant_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("tenants.id"), nullable=False, index=True)
    plant_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("plants.id"), nullable=False, index=True)
    asset_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("assets.id"), nullable=False, index=True)
    ts: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, index=True)

    vibration_rms: Mapped[float] = mapped_column(Float, nullable=False)
    temperature_c: Mapped[float] = mapped_column(Float, nullable=False)
    pressure_kpa: Mapped[float | None] = mapped_column(Float, nullable=True)
    rpm: Mapped[float | None] = mapped_column(Float, nullable=True)
    load_factor: Mapped[float] = mapped_column(Float, nullable=False, default=0.6)

    raw: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)

    tenant: Mapped["Tenant"] = relationship()
    plant: Mapped["Plant"] = relationship()
    asset: Mapped["Asset"] = relationship()

    __table_args__ = (Index("ix_telemetry_asset_ts", "asset_id", "ts"),)


class AnomalyEvent(Base, UUIDPrimaryKeyMixin, TimestampedMixin):
    __tablename__ = "anomaly_events"

    tenant_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("tenants.id"), nullable=False, index=True)
    plant_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("plants.id"), nullable=False, index=True)
    asset_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("assets.id"), nullable=False, index=True)
    ts: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, index=True)

    anomaly_score: Mapped[float] = mapped_column(Float, nullable=False)
    health_class: Mapped[str] = mapped_column(String(32), nullable=False)  # healthy / watch / warning / critical
    failure_risk: Mapped[float] = mapped_column(Float, nullable=False)  # 0..1
    urgency: Mapped[str] = mapped_column(String(32), nullable=False)  # low/medium/high/critical
    tta_hours: Mapped[float] = mapped_column(Float, nullable=False)  # time-to-attention estimate

    features: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)

    __table_args__ = (Index("ix_anomaly_asset_ts", "asset_id", "ts"),)


class PolicyProfile(Base, UUIDPrimaryKeyMixin, TimestampedMixin):
    __tablename__ = "policy_profiles"

    tenant_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("tenants.id"), nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(128), nullable=False)
    mode: Mapped[str] = mapped_column(String(32), nullable=False, default="balanced")
    weights: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    thresholds: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)

    __table_args__ = (UniqueConstraint("tenant_id", "name", name="uq_policy_tenant_name"),)


class DecisionRequest(Base, UUIDPrimaryKeyMixin, TimestampedMixin):
    __tablename__ = "decision_requests"

    tenant_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("tenants.id"), nullable=False, index=True)
    plant_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("plants.id"), nullable=False, index=True)
    asset_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("assets.id"), nullable=False, index=True)
    anomaly_event_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), ForeignKey("anomaly_events.id"), nullable=True)
    policy_profile_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), ForeignKey("policy_profiles.id"), nullable=True)
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="pending")  # pending/running/completed/failed

    context: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)


class OptionEvaluation(Base, UUIDPrimaryKeyMixin, TimestampedMixin):
    __tablename__ = "option_evaluations"

    tenant_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False, index=True)
    decision_request_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("decision_requests.id"), nullable=False, index=True)

    option_key: Mapped[str] = mapped_column(String(64), nullable=False)  # repair_now / reduce_load_and_inspect / delay_24h / etc
    label: Mapped[str] = mapped_column(String(200), nullable=False)

    carbon_kgco2e: Mapped[float] = mapped_column(Float, nullable=False)
    downtime_cost_usd: Mapped[float] = mapped_column(Float, nullable=False)
    maintenance_cost_usd: Mapped[float] = mapped_column(Float, nullable=False)
    production_impact_score: Mapped[float] = mapped_column(Float, nullable=False)
    residual_risk: Mapped[float] = mapped_column(Float, nullable=False)
    confidence: Mapped[float] = mapped_column(Float, nullable=False)

    weighted_score: Mapped[float] = mapped_column(Float, nullable=False)
    breakdown: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)

    decision_request: Mapped["DecisionRequest"] = relationship()

    __table_args__ = (UniqueConstraint("decision_request_id", "option_key", name="uq_option_req_key"),)


class AgentMessage(Base, UUIDPrimaryKeyMixin, TimestampedMixin):
    __tablename__ = "agent_messages"

    tenant_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False, index=True)
    decision_request_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("decision_requests.id"), nullable=False, index=True)
    agent_name: Mapped[str] = mapped_column(String(64), nullable=False)
    role: Mapped[str] = mapped_column(String(32), nullable=False, default="analysis")  # analysis/proposal/decision
    message: Mapped[str] = mapped_column(Text, nullable=False)
    data: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)

    decision_request: Mapped["DecisionRequest"] = relationship()

    __table_args__ = (Index("ix_agentmsg_req_agent", "decision_request_id", "agent_name"),)


class DecisionResult(Base, UUIDPrimaryKeyMixin, TimestampedMixin):
    __tablename__ = "decision_results"

    tenant_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False, index=True)
    decision_request_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("decision_requests.id"), nullable=False, unique=True)

    recommended_option_key: Mapped[str] = mapped_column(String(64), nullable=False)
    confidence: Mapped[float] = mapped_column(Float, nullable=False)
    rationale: Mapped[str] = mapped_column(Text, nullable=False)
    rejected_alternatives: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)

    requires_human_approval: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    approved_by_user_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), ForeignKey("users.id"), nullable=True)
    approved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    override_option_key: Mapped[str | None] = mapped_column(String(64), nullable=True)
    override_reason: Mapped[str | None] = mapped_column(Text, nullable=True)

    decision_request: Mapped["DecisionRequest"] = relationship()
    approved_by: Mapped["User"] = relationship(foreign_keys=[approved_by_user_id])


class WorkOrder(Base, UUIDPrimaryKeyMixin, TimestampedMixin):
    __tablename__ = "work_orders"

    tenant_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False, index=True)
    plant_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("plants.id"), nullable=False, index=True)
    asset_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("assets.id"), nullable=False, index=True)
    decision_result_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), ForeignKey("decision_results.id"), nullable=True)

    status: Mapped[str] = mapped_column(String(32), nullable=False, default="draft")  # draft/approved/dispatched/failed
    priority: Mapped[str] = mapped_column(String(32), nullable=False, default="medium")
    summary: Mapped[str] = mapped_column(String(255), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    scheduled_for: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    payload: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)

    plant: Mapped["Plant"] = relationship()
    asset: Mapped["Asset"] = relationship()
    decision_result: Mapped["DecisionResult"] = relationship()


class IntegrationLog(Base, UUIDPrimaryKeyMixin, TimestampedMixin):
    __tablename__ = "integration_logs"

    tenant_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False, index=True)
    integration: Mapped[str] = mapped_column(String(64), nullable=False)  # sap_pm / maximo / generic_webhook
    direction: Mapped[str] = mapped_column(String(16), nullable=False, default="outbound")
    status: Mapped[str] = mapped_column(String(32), nullable=False)  # queued/sent/retry/failed
    attempts: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    last_error: Mapped[str | None] = mapped_column(Text, nullable=True)
    payload: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    related_work_order_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), ForeignKey("work_orders.id"), nullable=True)

    work_order: Mapped["WorkOrder"] = relationship()


class ComplianceReport(Base, UUIDPrimaryKeyMixin, TimestampedMixin):
    __tablename__ = "compliance_reports"

    tenant_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False, index=True)
    decision_result_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("decision_results.id"), nullable=False, unique=True)

    title: Mapped[str] = mapped_column(String(255), nullable=False)
    content_json: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False)
    content_markdown: Mapped[str] = mapped_column(Text, nullable=False)

    decision_result: Mapped["DecisionResult"] = relationship()


class DigitalCarbonShadowSnapshot(Base, UUIDPrimaryKeyMixin, TimestampedMixin):
    __tablename__ = "carbon_shadows"

    tenant_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False, index=True)
    plant_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False, index=True)
    asset_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False, index=True)
    ts: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, index=True)
    shadow: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False)

    __table_args__ = (Index("ix_shadow_asset_ts", "asset_id", "ts"),)

