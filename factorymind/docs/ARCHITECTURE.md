# Architecture

FactoryMind is built as an **event-driven industrial AI platform**. Telemetry flows through Kafka-compatible topics (Redpanda), is analyzed by a hybrid predictive maintenance engine, then routed to a **LangGraph-based multi-agent decision workflow**. The outcome produces work order drafts, integration events, and audit-ready reports.

## Services

- `apps/telemetry-service`: simulated + ingest telemetry; publishes `telemetry.raw`
- `apps/detection-service`: hybrid anomaly + risk scoring; publishes `telemetry.analyzed` + `anomaly.events` + `decision.requests`
- `apps/carbon-service`: carbon estimation helpers + policy/EF tables; supports decision scoring
- `apps/decision-service`: **LangGraph** orchestration of named agents; publishes `decision.results` + `compliance.events`
- `apps/integration-service`: CMMS/ERP connector mocks + webhook dispatch + retry queue; publishes `workorders.created`
- `apps/report-service`: JSON/PDF reports from stored decisions + evidence; exposes export APIs
- `apps/api-gateway`: multi-tenant auth + REST aggregation + realtime streaming to web (WS/SSE)
- `apps/web`: Next.js dashboard

## Event topics

- `telemetry.raw`: raw sensor readings per asset
- `telemetry.analyzed`: enriched telemetry with anomaly + risk metadata
- `anomaly.events`: discrete anomaly detections
- `decision.requests`: request to evaluate maintenance options for an asset/event
- `decision.results`: final recommended action + option scores + confidence
- `workorders.created`: work order draft creation events
- `compliance.events`: audit trail records for compliance workflows

## Digital Carbon Shadow (per asset)

This is a **fast decision-state** model maintained in Redis + persisted snapshots in Postgres:
- asset metadata + plant/tenant
- latest telemetry snapshot
- anomaly score + health class + predicted failure risk
- operational mode + load factor + overdue factor
- energy intensity estimate
- production criticality
- carbon context (grid intensity, penalties, goals)
- decision options + scores
- recent agent discussion summary
- current recommendation + confidence

## Multi-agent orchestration (LangGraph)

Required named agents operate on shared state and emit proposals:

1. Sentinel Agent: monitors telemetry; anomaly signal summary
2. Carbon Accountant Agent: carbon estimation per option (logistics, wasted energy, emergency repair, delayed replacement)
3. Production Agent: throughput/downtime sensitivity + targets
4. Maintenance Planner Agent: feasibility (windows, parts, backlog)
5. Sustainability Agent: policy thresholds + penalties + goals
6. Negotiator Agent: gathers proposals, mediates tradeoffs, chooses final recommendation
7. Compliance Agent: persists rationale, evidence, assumptions, full event trace

The workflow includes:
- shared context/state
- intermediate proposals and agent messages
- consensus result + confidence
- fallback/retry handling for missing data or connector failures

## Enterprise requirements

- multi-tenant: `tenant_id` on all records
- multi-plant and multi-asset
- RBAC: Admin, Maintenance Manager, Sustainability Officer, Operations Head
- audit-ready records: immutable decision logs + evidence snapshots + exports
