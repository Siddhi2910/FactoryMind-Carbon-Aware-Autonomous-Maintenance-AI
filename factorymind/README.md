# FactoryMind: Carbon-Aware Autonomous Maintenance

FactoryMind is an event-driven, multi-agent industrial decision intelligence MVP for carbon-aware maintenance optimization across equipment health, downtime risk, and sustainability constraints.

## What’s inside

- **Next.js 14** web app (`apps/web`) with realtime updates, decision center, work orders, and audit-ready reports.
- **FastAPI services** for telemetry ingestion, predictive detection, carbon accounting, decision orchestration (LangGraph), CMMS/ERP integration, and reporting.
- **Redpanda (Kafka-compatible)** event bus with topics:
  - `telemetry.raw`, `telemetry.analyzed`, `anomaly.events`, `decision.requests`, `decision.results`, `workorders.created`, `compliance.events`
- **Postgres** for audit-grade records and multi-tenant enterprise data model
- **Redis** for low-latency streaming state and queues

## Quickstart (Docker)

1. Copy env:

```bash
cp .env.example .env
```

2. Start:

```bash
docker compose up --build
```

3. Open:
- Web: `http://localhost:3000`
- API gateway Swagger: `http://localhost:8000/docs`

## Demo scenario

The seeded demo includes an automotive/machining plant with assets:
- CNC spindle motor (gradual vibration + temperature rise)
- conveyor motor
- air compressor
- coolant pump

The simulator emits realistic telemetry; the Sentinel detects anomalies; agents negotiate a carbon-aware plan; the system drafts a work order and produces an audit-ready carbon decision report.

## Repo structure

See `docs/ARCHITECTURE.md` for the event flow, agents, and service boundaries.
