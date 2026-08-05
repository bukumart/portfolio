"""Original, deterministic behavioral scoring policy."""

from __future__ import annotations

import math
from collections import defaultdict
from collections.abc import Iterable
from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal

from menu_recommender.domain.models import Audience, PurchaseEvent, Recommendation

MODEL_VERSION = "behavioral-v1"


@dataclass(frozen=True, slots=True)
class ScoreWeights:
    frequency: float = 0.45
    quantity: float = 0.35
    freshness: float = 0.20

    def __post_init__(self) -> None:
        values = (self.frequency, self.quantity, self.freshness)
        if any(value < 0 for value in values):
            raise ValueError("weights cannot be negative")
        if not math.isclose(sum(values), 1.0, abs_tol=1e-9):
            raise ValueError("weights must sum to one")


DEFAULT_WEIGHTS = ScoreWeights()


@dataclass(slots=True)
class _Signals:
    order_ids: set[str]
    quantity: int
    latest: datetime
    revenue: Decimal


def _min_max(value: float, values: list[float]) -> float:
    low, high = min(values), max(values)
    return 1.0 if math.isclose(low, high) else (value - low) / (high - low)


def rank_events(
    events: Iterable[PurchaseEvent],
    *,
    audience: Audience,
    generated_at: datetime,
    top_k: int,
    minimum_events: int,
    excluded_items: frozenset[str] = frozenset(),
    weights: ScoreWeights = DEFAULT_WEIGHTS,
) -> list[Recommendation]:
    """Rank items per subject using frequency, quantity, and exponential freshness.

    Revenue is intentionally retained only as an observability signal: using it in the
    score can systematically favor expensive products over customer preference.
    """
    if generated_at.tzinfo is None:
        raise ValueError("generated_at must be timezone-aware")
    if top_k <= 0 or minimum_events <= 0:
        raise ValueError("top_k and minimum_events must be positive")

    aggregates: dict[tuple[str, str, str], _Signals] = {}
    for event in events:
        subject = event.location_id if audience is Audience.LOCATION else event.customer_key
        if subject is None or event.item_id in excluded_items or event.occurred_at > generated_at:
            continue
        key = (event.tenant_id, subject, event.item_id)
        signal = aggregates.get(key)
        if signal is None:
            aggregates[key] = _Signals(
                order_ids={event.order_id},
                quantity=event.quantity,
                latest=event.occurred_at,
                revenue=event.net_amount,
            )
        else:
            signal.order_ids.add(event.order_id)
            signal.quantity += event.quantity
            signal.latest = max(signal.latest, event.occurred_at)
            signal.revenue += event.net_amount

    by_subject: dict[tuple[str, str], list[tuple[str, _Signals]]] = defaultdict(list)
    for (tenant_id, subject_id, item_id), signal in aggregates.items():
        if len(signal.order_ids) >= minimum_events:
            by_subject[(tenant_id, subject_id)].append((item_id, signal))

    output: list[Recommendation] = []
    for (tenant_id, subject_id), candidates in sorted(by_subject.items()):
        frequencies = [float(len(signal.order_ids)) for _, signal in candidates]
        quantities = [float(signal.quantity) for _, signal in candidates]
        scored: list[tuple[str, float]] = []
        for item_id, signal in candidates:
            age_days = max(0.0, (generated_at - signal.latest).total_seconds() / 86_400)
            freshness = math.exp(-age_days / 30.0)
            score = (
                weights.frequency * _min_max(float(len(signal.order_ids)), frequencies)
                + weights.quantity * _min_max(float(signal.quantity), quantities)
                + weights.freshness * freshness
            )
            scored.append((item_id, min(1.0, max(0.0, score))))

        # Stable item-id tie-break makes reruns reproducible.
        for rank, (item_id, score) in enumerate(
            sorted(scored, key=lambda row: (-row[1], row[0]))[:top_k], start=1
        ):
            output.append(
                Recommendation(
                    tenant_id=tenant_id,
                    audience=audience,
                    subject_id=subject_id,
                    item_id=item_id,
                    rank=rank,
                    score=score,
                    generated_at=generated_at,
                    model_version=MODEL_VERSION,
                )
            )
    return output
