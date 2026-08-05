"""Pure domain models and recommendation policy."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, datetime
from math import isfinite


@dataclass(frozen=True, slots=True)
class Basket:
    """A completed basket within an isolated recommendation context."""

    basket_id: str
    tenant_id: str
    location_id: str
    occurred_at: datetime
    item_ids: tuple[str, ...]

    def __post_init__(self) -> None:
        required = (self.basket_id, self.tenant_id, self.location_id)
        if any(not value.strip() for value in required):
            raise ValueError("basket_id, tenant_id, and location_id must be non-empty")
        if self.occurred_at.tzinfo is None or self.occurred_at.utcoffset() is None:
            raise ValueError("occurred_at must be timezone-aware")

        normalized = tuple(sorted({item.strip() for item in self.item_ids if item.strip()}))
        object.__setattr__(self, "item_ids", normalized)

    @property
    def context(self) -> tuple[str, str]:
        return self.tenant_id, self.location_id


@dataclass(frozen=True, slots=True)
class Recommendation:
    tenant_id: str
    location_id: str
    item_id: str
    related_item_id: str
    rank: int
    cooccurrence_count: int
    support: float
    confidence: float
    lift: float
    generated_at: datetime

    def __post_init__(self) -> None:
        if self.item_id == self.related_item_id:
            raise ValueError("an item cannot recommend itself")
        if self.rank < 1 or self.cooccurrence_count < 1:
            raise ValueError("rank and cooccurrence_count must be positive")
        metrics = (self.support, self.confidence, self.lift)
        if not all(isfinite(value) and value >= 0 for value in metrics):
            raise ValueError("metrics must be finite and non-negative")


@dataclass(frozen=True, slots=True)
class RecommendationPolicy:
    """Business thresholds kept separate from the ranking implementation."""

    top_k: int = 5
    min_cooccurrence: int = 2
    min_confidence: float = 0.0
    min_lift: float = 0.0

    def __post_init__(self) -> None:
        if self.top_k < 1 or self.min_cooccurrence < 1:
            raise ValueError("top_k and min_cooccurrence must be positive")
        if self.min_confidence < 0 or self.min_lift < 0:
            raise ValueError("metric thresholds cannot be negative")


def utc_now() -> datetime:
    return datetime.now(UTC)
