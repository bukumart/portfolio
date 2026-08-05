"""Reusable business policies for validation and aggregation."""

from __future__ import annotations

from collections import defaultdict
from decimal import Decimal
from typing import Iterable

from tenant_analytics.domain.models import AnalyticsEvent, DailyMetric, Tenant


def select_eligible_tenants(tenants: Iterable[Tenant]) -> tuple[Tenant, ...]:
    """Return active tenants in deterministic order with unique identifiers."""
    selected: dict[str, Tenant] = {}
    for tenant in tenants:
        if tenant.active:
            if tenant.tenant_id in selected:
                raise ValueError(f"duplicate tenant_id: {tenant.tenant_id}")
            selected[tenant.tenant_id] = tenant
    return tuple(sorted(selected.values(), key=lambda item: item.tenant_id))


def aggregate_daily(events: Iterable[AnalyticsEvent]) -> tuple[DailyMetric, ...]:
    buckets: dict[tuple[str, str, str], tuple[int, Decimal]] = defaultdict(
        lambda: (0, Decimal("0"))
    )
    seen: set[tuple[str, str]] = set()
    for event in events:
        identity = (event.tenant_id, event.event_id)
        if identity in seen:
            continue
        seen.add(identity)
        key = (event.tenant_id, event.occurred_at.date().isoformat(), event.category)
        count, total = buckets[key]
        buckets[key] = count + 1, total + event.value

    return tuple(
        DailyMetric(*key, event_count=count, total_value=total)
        for key, (count, total) in sorted(buckets.items())
    )
