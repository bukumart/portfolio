from __future__ import annotations

import logging
from collections.abc import Iterable
from uuid import uuid4

from metricforge.domain.aggregation import aggregate_daily
from metricforge.domain.errors import ContractViolation, QualityGateFailed
from metricforge.domain.models import ActivityEvent, PipelineResult, RunWindow
from metricforge.ports import EventSource, MetricsRepository

logger = logging.getLogger(__name__)


class MetricsPipeline:
    """Coordinates extraction, validation, aggregation, and atomic publication."""

    def __init__(
        self,
        source: EventSource,
        repository: MetricsRepository,
        *,
        max_duplicate_ratio: float = 0.05,
    ) -> None:
        if not 0 <= max_duplicate_ratio <= 1:
            raise ValueError("max_duplicate_ratio must be between 0 and 1")
        self.source = source
        self.repository = repository
        self.max_duplicate_ratio = max_duplicate_ratio

    def run(self, window: RunWindow, *, run_id: str | None = None) -> PipelineResult:
        current_run = run_id or uuid4().hex
        rows = list(self.source.read(window))
        unique = self._deduplicate_and_validate(rows, window)
        duplicates = len(rows) - len(unique)
        ratio = duplicates / len(rows) if rows else 0.0
        if ratio > self.max_duplicate_ratio:
            raise QualityGateFailed(
                f"duplicate ratio {ratio:.2%} exceeds {self.max_duplicate_ratio:.2%}"
            )

        points = aggregate_daily(unique, current_run)
        self.repository.publish(points, window, current_run)
        logger.info(
            "metrics_run_completed",
            extra={
                "run_id": current_run,
                "input_rows": len(rows),
                "metrics_written": len(points),
            },
        )
        return PipelineResult(current_run, len(rows), len(unique), duplicates, len(points))

    @staticmethod
    def _deduplicate_and_validate(
        events: Iterable[ActivityEvent], window: RunWindow
    ) -> list[ActivityEvent]:
        seen: dict[str, ActivityEvent] = {}
        for event in events:
            if not window.contains(event.occurred_at):
                raise ContractViolation(f"event {event.event_id!r} falls outside the run window")
            previous = seen.get(event.event_id)
            if previous is not None and previous != event:
                raise ContractViolation(f"event_id {event.event_id!r} has conflicting payloads")
            seen[event.event_id] = event
        return sorted(seen.values(), key=lambda event: (event.occurred_at, event.event_id))

