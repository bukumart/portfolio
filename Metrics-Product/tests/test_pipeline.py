from datetime import UTC, datetime
from decimal import Decimal

import pytest

from metricforge.application.pipeline import MetricsPipeline
from metricforge.domain.errors import ContractViolation, QualityGateFailed
from metricforge.domain.models import ActivityEvent, EventKind, RunWindow


class Source:
    def __init__(self, events):
        self.events = events

    def read(self, window):
        return iter(self.events)


class Repository:
    def __init__(self):
        self.published = None

    def publish(self, points, window, run_id):
        self.published = (points, window, run_id)

    def checkpoint(self):
        return None


def make_event(event_id: str, amount: str = "10") -> ActivityEvent:
    return ActivityEvent(
        event_id,
        "tenant-a",
        datetime(2026, 1, 1, 2, tzinfo=UTC),
        EventKind.ORDER_COMPLETED,
        Decimal(amount),
    )


WINDOW = RunWindow(
    datetime(2026, 1, 1, tzinfo=UTC), datetime(2026, 1, 2, tzinfo=UTC)
)


def test_pipeline_deduplicates_identical_events() -> None:
    item = make_event("id-1")
    repository = Repository()
    result = MetricsPipeline(
        Source([item, item]), repository, max_duplicate_ratio=0.5
    ).run(WINDOW, run_id="run-1")
    assert result.input_rows == 2
    assert result.unique_rows == 1
    assert result.duplicate_rows == 1
    assert result.metrics_written == 6
    assert repository.published is not None


def test_pipeline_rejects_excessive_duplicates_before_publish() -> None:
    item = make_event("id-1")
    repository = Repository()
    with pytest.raises(QualityGateFailed):
        MetricsPipeline(Source([item, item]), repository).run(WINDOW)
    assert repository.published is None


def test_pipeline_rejects_conflicting_duplicate_payload() -> None:
    with pytest.raises(ContractViolation, match="conflicting"):
        events = [make_event("same", "10"), make_event("same", "20")]
        MetricsPipeline(Source(events), Repository()).run(WINDOW)


def test_pipeline_rejects_out_of_window_event() -> None:
    item = ActivityEvent(
        "id",
        "tenant",
        datetime(2026, 1, 2, tzinfo=UTC),
        EventKind.ORDER_COMPLETED,
    )
    with pytest.raises(ContractViolation, match="outside"):
        MetricsPipeline(Source([item]), Repository()).run(WINDOW)
