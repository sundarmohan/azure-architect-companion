from datetime import datetime, timedelta, timezone
from types import SimpleNamespace

import pytest

from app.domains.monitoring.metric_thresholds import evaluate_threshold


@pytest.mark.parametrize(
    ("required", "history", "status", "streak"),
    [
        (1, {0: 90}, "breached", 1),
        (1, {0: 80}, "within", 0),
        (3, {0: 90, 1: 95, 2: 91}, "breached", 3),
        (3, {0: 90, 1: 80, 2: 91}, "pending", 1),
        (3, {0: 90, 2: 91, 3: 92}, "insufficient_samples", 1),
        (3, {0: 70, 1: 95, 2: 91}, "within", 0),
    ],
)
def test_sustained_threshold_uses_consecutive_hourly_samples(required, history, status, streak):
    now = datetime(2026, 11, 29, 12, tzinfo=timezone.utc)
    threshold = SimpleNamespace(
        resource_id="resource", metric="CPU", aggregation="average", unit="Percent",
        direction="above", limit=80, consecutive_samples=required,
    )
    snapshot = SimpleNamespace(status="synced")
    points = [
        {"timestamp": (now - timedelta(hours=age)).isoformat(), "value": value}
        for age, value in history.items()
    ]
    series = {("resource", "CPU", "average"): (SimpleNamespace(unit="Percent"), points)}

    assessment = evaluate_threshold(snapshot, threshold, series, now)

    assert assessment.status == status
    assert assessment.breach_streak == streak
    assert assessment.freshness == "recent"
