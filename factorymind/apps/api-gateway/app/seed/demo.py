from __future__ import annotations

from datetime import datetime, timezone, timedelta

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from factorymind_shared.db.models import Asset, Plant, PolicyProfile, Tenant, User

from ..core.security import hash_password


async def seed_demo(session: AsyncSession) -> None:
    existing = await session.execute(select(Tenant).where(Tenant.slug == "acme-machining"))
    if existing.scalar_one_or_none():
        return

    tenant = Tenant(name="Acme Machining Group", slug="acme-machining")
    session.add(tenant)
    await session.flush()

    plant = Plant(
        tenant_id=tenant.id,
        name="Detroit Automotive Machining Plant",
        location="Detroit, MI",
        grid_region="US-MIDWEST",
    )
    session.add(plant)
    await session.flush()

    # Users (password: demo1234)
    pw = hash_password("demo1234")
    session.add_all(
        [
            User(tenant_id=tenant.id, email="admin@acme.example", name="A. Admin", role="Admin", password_hash=pw),
            User(
                tenant_id=tenant.id,
                email="maint@acme.example",
                name="M. Maintenance",
                role="Maintenance Manager",
                password_hash=pw,
            ),
            User(
                tenant_id=tenant.id,
                email="sustain@acme.example",
                name="S. Sustainability",
                role="Sustainability Officer",
                password_hash=pw,
            ),
            User(
                tenant_id=tenant.id,
                email="ops@acme.example",
                name="O. Operations",
                role="Operations Head",
                password_hash=pw,
            ),
        ]
    )

    now = datetime.now(timezone.utc)
    overdue = now - timedelta(days=110)

    assets = [
        Asset(
            tenant_id=tenant.id,
            plant_id=plant.id,
            name="CNC Spindle Motor #3",
            asset_type="spindle_motor",
            criticality=5,
            rated_power_kw=12.5,
            asset_metadata={"line": "CNC-Cell-A", "make": "Siemens", "model": "1PH8"},
            last_maintenance_at=overdue,
            maintenance_interval_days=90,
        ),
        Asset(
            tenant_id=tenant.id,
            plant_id=plant.id,
            name="Conveyor Motor #1",
            asset_type="conveyor_motor",
            criticality=4,
            rated_power_kw=7.5,
            asset_metadata={"line": "Line-2", "make": "ABB"},
            last_maintenance_at=now - timedelta(days=40),
            maintenance_interval_days=90,
        ),
        Asset(
            tenant_id=tenant.id,
            plant_id=plant.id,
            name="Air Compressor #2",
            asset_type="air_compressor",
            criticality=4,
            rated_power_kw=22.0,
            asset_metadata={"area": "Utilities", "make": "Atlas Copco"},
            last_maintenance_at=now - timedelta(days=70),
            maintenance_interval_days=120,
        ),
        Asset(
            tenant_id=tenant.id,
            plant_id=plant.id,
            name="Coolant Pump #7",
            asset_type="coolant_pump",
            criticality=3,
            rated_power_kw=4.0,
            asset_metadata={"cell": "CNC-Cell-B", "make": "Grundfos"},
            last_maintenance_at=now - timedelta(days=20),
            maintenance_interval_days=60,
        ),
    ]
    session.add_all(assets)

    policy = PolicyProfile(
        tenant_id=tenant.id,
        name="Default Balanced",
        mode="balanced",
        weights={"risk": 0.40, "carbon": 0.20, "downtime": 0.30, "cost": 0.10},
        thresholds={
            "auto_work_order_min_risk": 0.70,
            "auto_work_order_min_urgency": "high",
            "human_approval_required": True,
        },
    )
    session.add(policy)

    await session.commit()

