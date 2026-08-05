"""Ports implemented by infrastructure adapters."""

from __future__ import annotations

from collections.abc import Iterable
from datetime import datetime
from typing import Protocol

from menu_recommender.domain.models import PurchaseEvent, Recommendation


class TransactionSource(Protocol):
    def active_tenants(self) -> Iterable[str]: ...

    def events(self, tenant_id: str, start: datetime, end: datetime) -> Iterable[PurchaseEvent]: ...

    def excluded_items(self, tenant_id: str) -> frozenset[str]: ...


class RecommendationSink(Protocol):
    def replace_snapshot(
        self, tenant_id: str, generated_at: datetime, rows: Iterable[Recommendation]
    ) -> int: ...


class RunLedger(Protocol):
    def begin(self, tenant_id: str, run_id: str, started_at: datetime) -> bool: ...

    def succeed(
        self, tenant_id: str, run_id: str, row_count: int, finished_at: datetime
    ) -> None: ...

    def fail(self, tenant_id: str, run_id: str, reason: str, finished_at: datetime) -> None: ...
