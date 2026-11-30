"""Database-backed checks for the shared monitoring alert lifecycle (MONITORNETWORK.md alerting rules)."""

import asyncio
from datetime import datetime, timedelta, timezone
from uuid import uuid4

from sqlalchemy import select

from app.db.session import SessionLocal, engine
from app.domains.access.models import Client
from app.domains.monitoring.alerts import escalate_unattended, publish_signals
from app.domains.monitoring.engine import Signal
from app.domains.monitoring.intelligence_models import MonitoringAlert, MonitoringAlertEvent

SOURCE = "lifecycle-test"


def signal(severity="medium", resource="vm-1"):
    return Signal(key_parts=("cpu", resource), category="performance", severity=severity, method="threshold",
                  source="azure_monitor", title=f"CPU high on {resource}", summary="CPU above threshold",
                  resource_id=f"/subscriptions/x/resourceGroups/rg/providers/Microsoft.Compute/virtualMachines/{resource}",
                  resource_name=resource)


async def scenario():
    try:
        async with SessionLocal() as db:
            client = Client(name=f"lifecycle-{uuid4()}")
            db.add(client)
            await db.commit()
            client_id, subscription_id = client.id, uuid4()
            start = datetime.now(timezone.utc) - timedelta(hours=6)

            async def publish(signals, minutes, **kwargs):
                counts = await publish_signals(db, client_id, subscription_id, SOURCE, signals,
                                               now=start + timedelta(minutes=minutes), **kwargs)
                await db.commit()
                return counts

            async def alerts():
                db.expire_all()
                return (await db.scalars(select(MonitoringAlert).where(
                    MonitoringAlert.client_id == client_id).order_by(MonitoringAlert.created_at))).all()

            # Duplicate signals in one evaluation collapse to the most severe one.
            assert (await publish([signal(), signal("high")], 0))["created"] == 1
            assert (await alerts())[0].severity == "high"
            # Repeats update the same alert; an untouched (new) alert follows the current severity.
            assert (await publish([signal()], 10))["updated"] == 1
            assert (await publish([signal("critical")], 15))["updated"] == 1
            [alert] = await alerts()
            assert alert.occurrence_count == 3 and alert.severity == "critical"

            # Partial evidence never counts as recovery.
            for minute in (20, 30, 40):
                assert (await publish([], minute, complete=False))["resolved"] == 0
            assert (await alerts())[0].clear_count == 0

            # Hysteresis: one clean evaluation is not enough, the second resolves.
            assert (await publish([], 50))["resolved"] == 0
            assert (await publish([], 60))["resolved"] == 1
            [alert] = await alerts()
            assert alert.status == "resolved" and alert.resolved_at is not None

            # The condition returns within the cooldown: the same alert reopens.
            assert (await publish([signal()], 70, cooldown_minutes=60))["reopened"] == 1
            [alert] = await alerts()
            assert alert.status == "new" and alert.resolved_at is None

            # Outside the cooldown a new alert is created instead of reopening the old one.
            await publish([], 80)
            await publish([], 90)
            assert (await publish([signal()], 90 + 180, cooldown_minutes=60))["created"] == 1
            assert [row.status for row in await alerts()] == ["resolved", "new"]

            # Unattended medium/high alerts escalate after 4 hours, once per day.
            other = signal("medium", "vm-2")
            await publish([other], 0)
            await publish([other], 300)
            now = start + timedelta(minutes=300)
            assert await escalate_unattended(db, client_id, subscription_id, now) == 1
            await db.commit()
            assert await escalate_unattended(db, client_id, subscription_id, now) == 0
            escalated = next(row for row in await alerts() if row.resource_name == "vm-2")
            assert escalated.severity == "high"

            kinds = set((await db.scalars(select(MonitoringAlertEvent.kind).join(
                MonitoringAlert, MonitoringAlert.id == MonitoringAlertEvent.alert_id).where(
                MonitoringAlert.client_id == client_id))).all())
            assert {"detected", "escalated", "auto_resolved", "reopened", "unattended_escalation"} <= kinds

            await db.delete(await db.get(Client, client_id))
            await db.commit()
    finally:
        await engine.dispose()


def test_alert_lifecycle_dedup_hysteresis_reopen_and_escalation():
    asyncio.run(scenario())


async def concurrent_and_stale():
    try:
        async with SessionLocal() as db:
            client = Client(name=f"lifecycle-{uuid4()}")
            db.add(client)
            await db.commit()
        client_id, subscription_id = client.id, uuid4()

        async def publish_in_own_session(**kwargs):
            async with SessionLocal() as session:
                counts = await publish_signals(session, client_id, subscription_id, SOURCE, [signal()], **kwargs)
                await session.commit()
                return counts

        # Two evaluations racing for a new condition must not violate the active dedup-key index.
        results = await asyncio.gather(publish_in_own_session(), publish_in_own_session())
        assert sorted(result["created"] for result in results) == [0, 1]

        async with SessionLocal() as db:
            key = signal().dedup_key
            for _ in range(3):  # stale evidence is retained, never counted as recovery
                assert (await publish_signals(db, client_id, subscription_id, SOURCE, [], retain={key}))["resolved"] == 0
                await db.commit()
            [alert] = (await db.scalars(select(MonitoringAlert).where(MonitoringAlert.client_id == client_id))).all()
            assert alert.status == "new" and alert.clear_count == 0 and alert.occurrence_count == 2
            await db.delete(await db.get(Client, client_id))
            await db.commit()
    finally:
        await engine.dispose()


def test_concurrent_publishers_share_one_alert_and_stale_evidence_is_retained():
    asyncio.run(concurrent_and_stale())
