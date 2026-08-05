from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from decimal import Decimal

import pytest

from menu_recommender.application.service import GenerateRecommendations
from menu_recommender.domain.models import PurchaseEvent, Recommendation

NOW = datetime(2026, 2, 1, tzinfo=UTC)


@dataclass
class FakeStore:
    rows: list[PurchaseEvent]
    allow_begin: bool = True
    published: list[Recommendation] = field(default_factory=list)
    succeeded: tuple[str, int] | None = None
    failed: tuple[str, str] | None = None

    def active_tenants(self) -> list[str]:
        return ["tenant-a"]

    def events(self, tenant_id: str, start: datetime, end: datetime) -> list[PurchaseEvent]:
        assert tenant_id == "tenant-a"
        assert start == NOW - timedelta(days=30)
        return self.rows

    def excluded_items(self, tenant_id: str) -> frozenset[str]:
        return frozenset()

    def replace_snapshot(
        self, tenant_id: str, generated_at: datetime, rows: list[Recommendation]
    ) -> int:
        self.published = list(rows)
        return len(self.published)

    def begin(self, tenant_id: str, run_id: str, started_at: datetime) -> bool:
        return self.allow_begin

    def succeed(self, tenant_id: str, run_id: str, row_count: int, finished_at: datetime) -> None:
        self.succeeded = (run_id, row_count)

    def fail(self, tenant_id: str, run_id: str, reason: str, finished_at: datetime) -> None:
        self.failed = (run_id, reason)


def purchase(order: str) -> PurchaseEvent:
    return PurchaseEvent(
        "tenant-a",
        order,
        NOW - timedelta(days=1),
        "location-a",
        "item-a",
        1,
        Decimal("5"),
        "customer-a",
    )


def service(store: FakeStore) -> GenerateRecommendations:
    return GenerateRecommendations(store, store, store, lookback_days=30, top_k=5, minimum_events=2)


def test_service_publishes_both_audiences_and_completes_ledger() -> None:
    store = FakeStore([purchase("o1"), purchase("o2")])

    summary = service(store).execute("tenant-a", NOW, "run-1")

    assert summary.published_rows == 2
    assert {row.audience.value for row in store.published} == {"location", "customer"}
    assert store.succeeded == ("run-1", 2)


def test_duplicate_run_is_skipped_without_reading_or_publishing() -> None:
    store = FakeStore([], allow_begin=False)

    summary = service(store).execute("tenant-a", NOW, "same-run")

    assert summary.skipped is True
    assert store.published == []


def test_failure_is_recorded_and_reraised() -> None:
    store = FakeStore([])

    def broken_events(tenant_id: str, start: datetime, end: datetime) -> list[PurchaseEvent]:
        raise RuntimeError("source unavailable")

    store.events = broken_events  # type: ignore[method-assign]
    with pytest.raises(RuntimeError, match="source unavailable"):
        service(store).execute("tenant-a", NOW, "run-failed")

    assert store.failed == ("run-failed", "source unavailable")
