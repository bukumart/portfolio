from __future__ import annotations

from collections.abc import Iterable
from typing import Protocol

from metricforge.domain.models import ActivityEvent, MetricPoint, RunWindow


class EventSource(Protocol):
    def read(self, window: RunWindow) -> Iterable[ActivityEvent]: ...


class MetricsRepository(Protocol):
    def publish(
        self, points: list[MetricPoint], window: RunWindow, run_id: str
    ) -> None: ...

    def checkpoint(self) -> str | None: ...

