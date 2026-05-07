from __future__ import annotations

import uuid
from datetime import datetime, timezone
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from factorymind_shared.db.models import (
    AgentMessage,
    ComplianceReport,
    DecisionRequest,
    DecisionResult,
    DigitalCarbonShadowSnapshot,
    OptionEvaluation,
    PolicyProfile,
)


async def upsert_decision_request(
    session: AsyncSession,
    *,
    tenant_id: uuid.UUID,
    plant_id: uuid.UUID,
    asset_id: uuid.UUID,
    correlation_id: uuid.UUID | None,
    context: dict[str, Any],
) -> DecisionRequest:
    if correlation_id:
        q = await session.execute(select(DecisionRequest).where(DecisionRequest.id == correlation_id))
        existing = q.scalar_one_or_none()
        if existing:
            existing.status = "running"
            existing.context = {**(existing.context or {}), **context}
            await session.flush()
            return existing

    req = DecisionRequest(tenant_id=tenant_id, plant_id=plant_id, asset_id=asset_id, status="running", context=context)
    session.add(req)
    await session.flush()
    return req


async def persist_messages(session: AsyncSession, *, tenant_id: uuid.UUID, request_id: uuid.UUID, messages: list[dict[str, Any]]) -> None:
    for m in messages:
        session.add(
            AgentMessage(
                tenant_id=tenant_id,
                decision_request_id=request_id,
                agent_name=m.get("agent", "unknown"),
                role=m.get("role", "analysis"),
                message=m.get("message", ""),
                data=m.get("data", {}),
            )
        )


async def persist_options(session: AsyncSession, *, tenant_id: uuid.UUID, request_id: uuid.UUID, options: list[dict[str, Any]]) -> None:
    for o in options:
        session.add(
            OptionEvaluation(
                tenant_id=tenant_id,
                decision_request_id=request_id,
                option_key=o["option_key"],
                label=o["label"],
                carbon_kgco2e=o["carbon_kgco2e"],
                downtime_cost_usd=o["downtime_cost_usd"],
                maintenance_cost_usd=o["maintenance_cost_usd"],
                production_impact_score=o["production_impact_score"],
                residual_risk=o["residual_risk"],
                confidence=o["confidence"],
                weighted_score=o["weighted_score"],
                breakdown=o.get("breakdown", {}),
            )
        )


async def persist_result(
    session: AsyncSession,
    *,
    tenant_id: uuid.UUID,
    request_id: uuid.UUID,
    recommended_option_key: str,
    confidence: float,
    rationale: str,
    rejected: dict[str, Any],
    requires_human_approval: bool = True,
) -> DecisionResult:
    q = await session.execute(select(DecisionResult).where(DecisionResult.decision_request_id == request_id))
    existing = q.scalar_one_or_none()
    if existing:
        existing.recommended_option_key = recommended_option_key
        existing.confidence = confidence
        existing.rationale = rationale
        existing.rejected_alternatives = rejected
        existing.requires_human_approval = requires_human_approval
        await session.flush()
        return existing

    res = DecisionResult(
        tenant_id=tenant_id,
        decision_request_id=request_id,
        recommended_option_key=recommended_option_key,
        confidence=confidence,
        rationale=rationale,
        rejected_alternatives=rejected,
        requires_human_approval=requires_human_approval,
    )
    session.add(res)
    await session.flush()
    return res


async def persist_compliance_report(
    session: AsyncSession,
    *,
    tenant_id: uuid.UUID,
    decision_result_id: uuid.UUID,
    report_json: dict[str, Any],
) -> ComplianceReport:
    q = await session.execute(select(ComplianceReport).where(ComplianceReport.decision_result_id == decision_result_id))
    existing = q.scalar_one_or_none()
    md = _render_markdown(report_json)
    if existing:
        existing.content_json = report_json
        existing.content_markdown = md
        await session.flush()
        return existing

    rep = ComplianceReport(
        tenant_id=tenant_id,
        decision_result_id=decision_result_id,
        title=report_json.get("title") or "Audit-ready carbon decision report aligned for compliance workflows",
        content_json=report_json,
        content_markdown=md,
    )
    session.add(rep)
    await session.flush()
    return rep


async def persist_shadow_snapshot(
    session: AsyncSession,
    *,
    tenant_id: uuid.UUID,
    plant_id: uuid.UUID,
    asset_id: uuid.UUID,
    ts: datetime,
    shadow: dict[str, Any],
) -> None:
    session.add(DigitalCarbonShadowSnapshot(tenant_id=tenant_id, plant_id=plant_id, asset_id=asset_id, ts=ts, shadow=shadow))


def _render_markdown(report: dict[str, Any]) -> str:
    asset = report.get("asset") or {}
    selected = report.get("selected_action") or {}
    lines = []
    lines.append(f"## {report.get('title','Audit-ready carbon decision report aligned for compliance workflows')}")
    lines.append("")
    lines.append(f"- **Generated at**: {report.get('generated_at')}")
    lines.append(f"- **Asset**: {asset.get('name')} ({asset.get('type')})")
    lines.append(f"- **Recommended action**: `{selected.get('recommended_option_key')}` (confidence {selected.get('confidence')})")
    lines.append("")
    lines.append("### Rationale")
    lines.append(str(selected.get("rationale") or ""))
    lines.append("")
    lines.append("### Options")
    for o in report.get("options_generated", []):
        lines.append(
            f"- `{o['option_key']}` score={o['weighted_score']:.3f} risk={o['residual_risk']:.2f} carbon={o['carbon_kgco2e']:.1f}kg "
            f"downtime=${o['downtime_cost_usd']:.0f} maint=${o['maintenance_cost_usd']:.0f}"
        )
    return "\n".join(lines) + "\n"

