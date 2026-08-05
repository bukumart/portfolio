import sqlite3
from datetime import UTC, date, datetime
from decimal import Decimal

import pytest

from metricforge.adapters.sqlite_repository import SqliteMetricsRepository
from metricforge.domain.errors import ConcurrentRunError
from metricforge.domain.models import MetricName, MetricPoint, RunWindow


def test_publish_is_idempotent_and_updates_checkpoint(tmp_path) -> None:
    database = tmp_path / "metrics.db"
    repository = SqliteMetricsRepository(database)
    repository.migrate()
    window = RunWindow(
        datetime(2026, 1, 1, tzinfo=UTC), datetime(2026, 1, 2, tzinfo=UTC)
    )
    repository.publish(
        [MetricPoint("tenant", date(2026, 1, 1), MetricName.GROSS_REVENUE, Decimal("10"), "run-1")],
        window,
        "run-1",
    )
    repository.publish(
        [MetricPoint("tenant", date(2026, 1, 1), MetricName.GROSS_REVENUE, Decimal("12"), "run-2")],
        window,
        "run-2",
    )
    with sqlite3.connect(database) as connection:
        rows = connection.execute("SELECT value, run_id FROM daily_metrics").fetchall()
    assert rows == [("12", "run-2")]
    assert repository.checkpoint() == window.end.isoformat()


def test_older_window_cannot_overwrite_newer_checkpoint(tmp_path) -> None:
    repository = SqliteMetricsRepository(tmp_path / "metrics.db")
    repository.migrate()
    newer = RunWindow(
        datetime(2026, 1, 2, tzinfo=UTC), datetime(2026, 1, 3, tzinfo=UTC)
    )
    older = RunWindow(
        datetime(2026, 1, 1, tzinfo=UTC), datetime(2026, 1, 2, tzinfo=UTC)
    )
    repository.publish([], newer, "newer")
    with pytest.raises(ConcurrentRunError):
        repository.publish([], older, "older")

