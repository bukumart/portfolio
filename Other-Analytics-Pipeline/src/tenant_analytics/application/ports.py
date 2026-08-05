"""Ports implemented by infrastructure adapters."""

from __future__ import annotations

from datetime import datetime
from typing import Iterable, Protocol

from tenant_analytics.domain.models import AnalyticsEvent, DailyMetric, Tenant


class TenantCatalog(Protocol):
    def list_tenants(self) -> Iterable[Tenant]: ...


class EventSource(Protocol):
    def read_events(
        self, tenant: Tenant, start_inclusive: datetime, end_exclusive: datetime
    ) -> Iterable[AnalyticsEvent]: ...


class MetricStore(Protocol):
    def upsert(self, metrics: Iterable[DailyMetric]) -> int: ...


class CheckpointStore(Protocol):
    def get(self, pipeline_name: str) -> datetime | None: ...

    def save(self, pipeline_name: str, watermark: datetime) -> None: ...
