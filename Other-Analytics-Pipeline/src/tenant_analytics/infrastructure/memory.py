"""Deterministic adapters for local execution and tests."""

from dataclasses import dataclass, field
from datetime import datetime
from typing import Iterable

from tenant_analytics.domain.models import AnalyticsEvent, DailyMetric, Tenant


@dataclass
class MemoryCatalog:
    tenants: tuple[Tenant, ...]

    def list_tenants(self) -> Iterable[Tenant]:
        return self.tenants


@dataclass
class MemoryEventSource:
    events: tuple[AnalyticsEvent, ...]

    def read_events(self, tenant: Tenant, start_inclusive: datetime,
                    end_exclusive: datetime) -> Iterable[AnalyticsEvent]:
        return (event for event in self.events if event.tenant_id == tenant.tenant_id
                and start_inclusive <= event.occurred_at < end_exclusive)


@dataclass
class MemoryMetricStore:
    rows: dict[tuple[str, str, str], DailyMetric] = field(default_factory=dict)

    def upsert(self, metrics: Iterable[DailyMetric]) -> int:
        count = 0
        for metric in metrics:
            self.rows[metric.natural_key] = metric
            count += 1
        return count


@dataclass
class MemoryCheckpointStore:
    values: dict[str, datetime] = field(default_factory=dict)

    def get(self, pipeline_name: str) -> datetime | None:
        return self.values.get(pipeline_name)

    def save(self, pipeline_name: str, watermark: datetime) -> None:
        previous = self.values.get(pipeline_name)
        if previous is not None and watermark < previous:
            raise ValueError("checkpoint cannot move backwards")
        self.values[pipeline_name] = watermark
