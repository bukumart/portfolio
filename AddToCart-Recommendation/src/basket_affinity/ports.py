"""Application boundaries implemented by infrastructure adapters."""

from __future__ import annotations

from collections.abc import Iterable, Iterator, Sequence
from datetime import datetime
from typing import Protocol

from .domain import Basket, Recommendation


class BasketSource(Protocol):
    def read(self, *, start: datetime, end: datetime) -> Iterator[Basket]: ...


class RecommendationStore(Protocol):
    def publish(self, recommendations: Sequence[Recommendation]) -> str: ...


class ItemEligibility(Protocol):
    def is_eligible(self, *, tenant_id: str, location_id: str, item_id: str) -> bool: ...


class AcceptAllItems:
    def is_eligible(self, *, tenant_id: str, location_id: str, item_id: str) -> bool:
        return True


class SetBasedEligibility:
    """In-memory allow/block policy suitable for tests and small reference sets."""

    def __init__(self, blocked: Iterable[tuple[str, str, str]] = ()) -> None:
        self._blocked = frozenset(blocked)

    def is_eligible(self, *, tenant_id: str, location_id: str, item_id: str) -> bool:
        return (tenant_id, location_id, item_id) not in self._blocked
