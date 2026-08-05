"""Immutable domain objects with no infrastructure dependencies."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import UTC, datetime
from decimal import Decimal
from types import MappingProxyType
from typing import Mapping


@dataclass(frozen=True, slots=True)
class Tenant:
    tenant_id: str
    source_key: str
    active: bool = True

    def __post_init__(self) -> None:
        if not self.tenant_id.strip() or not self.source_key.strip():
            raise ValueError("tenant_id and source_key must be non-empty")


@dataclass(frozen=True, slots=True)
class AnalyticsEvent:
    event_id: str
    tenant_id: str
    occurred_at: datetime
    category: str
    value: Decimal = Decimal("0")
    attributes: Mapping[str, str] = field(default_factory=dict)

    def __post_init__(self) -> None:
        if not self.event_id.strip() or not self.tenant_id.strip() or not self.category.strip():
            raise ValueError("event_id, tenant_id, and category must be non-empty")
        if self.occurred_at.tzinfo is None or self.occurred_at.utcoffset() is None:
            raise ValueError("occurred_at must be timezone-aware")
        object.__setattr__(self, "occurred_at", self.occurred_at.astimezone(UTC))
        object.__setattr__(self, "attributes", MappingProxyType(dict(self.attributes)))


@dataclass(frozen=True, slots=True)
class DailyMetric:
    tenant_id: str
    metric_date: str
    category: str
    event_count: int
    total_value: Decimal

    @property
    def natural_key(self) -> tuple[str, str, str]:
        return self.tenant_id, self.metric_date, self.category
