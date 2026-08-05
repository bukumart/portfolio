"""Use-case orchestration with explicit incremental semantics."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, datetime, timedelta

from tenant_analytics.application.ports import CheckpointStore, EventSource, MetricStore, TenantCatalog
from tenant_analytics.domain.policies import aggregate_daily, select_eligible_tenants


@dataclass(frozen=True, slots=True)
class RunResult:
    started_at: datetime
    ended_at: datetime
    tenant_count: int
    extracted_events: int
    written_metrics: int


class Pipeline:
    """Coordinates one bounded, idempotent analytics run."""

    def __init__(self, *, name: str, catalog: TenantCatalog, source: EventSource,
                 store: MetricStore, checkpoints: CheckpointStore,
                 lookback: timedelta = timedelta(days=2)) -> None:
        if not name.strip() or lookback < timedelta(0):
            raise ValueError("name must be non-empty and lookback cannot be negative")
        self._name, self._catalog, self._source = name, catalog, source
        self._store, self._checkpoints, self._lookback = store, checkpoints, lookback

    def run(self, *, until: datetime | None = None) -> RunResult:
        if until is not None and (until.tzinfo is None or until.utcoffset() is None):
            raise ValueError("until must be timezone-aware")
        end = (until or datetime.now(UTC)).astimezone(UTC)
        checkpoint = self._checkpoints.get(self._name)
        start = checkpoint - self._lookback if checkpoint else end - self._lookback
        tenants = select_eligible_tenants(self._catalog.list_tenants())
        events = [event for tenant in tenants
                  for event in self._source.read_events(tenant, start, end)
                  if event.tenant_id == tenant.tenant_id and start <= event.occurred_at < end]
        metrics = aggregate_daily(events)
        written = self._store.upsert(metrics)
        self._checkpoints.save(self._name, end)
        return RunResult(start, end, len(tenants), len(events), written)
