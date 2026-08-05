"""Deterministic aggregation and risk scoring."""

from __future__ import annotations

from collections import defaultdict
from decimal import Decimal
from statistics import median
from typing import Iterable

from .domain import ActorSignal, DailySignal, EventKind, TransactionEvent
from .policy import RiskPolicy

GroupKey = tuple[str, str, str]


def aggregate(
    events: Iterable[TransactionEvent], policy: RiskPolicy
) -> tuple[list[DailySignal], list[ActorSignal]]:
    unique: dict[str, TransactionEvent] = {}
    for event in events:
        previous = unique.setdefault(event.event_id, event)
        if previous != event:
            raise ValueError(f"conflicting duplicate event_id: {event.event_id}")

    groups: dict[GroupKey, list[TransactionEvent]] = defaultdict(list)
    for event in unique.values():
        key = (event.tenant_id, event.location_id, event.normalized_time.date().isoformat())
        groups[key].append(event)

    daily: list[DailySignal] = []
    actors: list[ActorSignal] = []
    for key in sorted(groups):
        tenant, location, day = key
        rows = groups[key]
        totals = {kind: Decimal("0") for kind in EventKind}
        sessions: list[int] = []
        actor_totals: dict[str, Decimal] = defaultdict(lambda: Decimal("0"))
        actor_counts: dict[str, int] = defaultdict(int)
        for row in rows:
            totals[row.kind] += row.amount
            if row.kind is EventKind.SALE and row.session_seconds is not None:
                sessions.append(row.session_seconds)
            if row.kind is EventKind.REMOVAL and row.actor_id:
                actor_totals[row.actor_id] += row.amount
                actor_counts[row.actor_id] += 1

        exceptions = sum((totals[k] for k in EventKind if k is not EventKind.SALE), Decimal("0"))
        sales = totals[EventKind.SALE]
        ratio = exceptions / sales if sales >= policy.minimum_sales and sales else None
        long_count = sum(value > policy.long_session_seconds for value in sessions)
        score, reasons = _score(ratio, long_count, policy)
        base_id = f"{tenant}:{location}:{day}"
        daily.append(
            DailySignal(
                signal_id=base_id,
                tenant_id=tenant,
                location_id=location,
                business_date=day,
                gross_sales=sales,
                removal_amount=totals[EventKind.REMOVAL],
                cancellation_amount=totals[EventKind.CANCELLATION],
                void_amount=totals[EventKind.VOID],
                non_sale_amount=totals[EventKind.NON_SALE],
                exception_ratio=ratio,
                median_session_seconds=float(median(sessions)) if sessions else None,
                long_session_count=long_count,
                risk_score=score,
                reasons=tuple(reasons),
            )
        )
        actors.extend(
            ActorSignal(
                signal_id=f"{base_id}:{actor}",
                tenant_id=tenant,
                location_id=location,
                business_date=day,
                actor_id=actor,
                removal_amount=actor_totals[actor],
                removal_count=actor_counts[actor],
            )
            for actor in sorted(actor_totals)
        )
    return daily, actors


def _score(ratio: Decimal | None, long_count: int, policy: RiskPolicy) -> tuple[int, list[str]]:
    score = 0
    reasons: list[str] = []
    if ratio is not None and ratio >= policy.exception_ratio_critical:
        score += 70
        reasons.append("critical_exception_ratio")
    elif ratio is not None and ratio >= policy.exception_ratio_warning:
        score += 40
        reasons.append("elevated_exception_ratio")
    if long_count >= policy.long_session_count_warning:
        score += 30
        reasons.append("repeated_long_sessions")
    return min(score, 100), reasons
