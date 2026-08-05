"""Use case orchestration and a deterministic association-rule implementation."""

from __future__ import annotations

from collections import Counter, defaultdict
from collections.abc import Iterable
from dataclasses import dataclass
from datetime import datetime
from itertools import combinations

from .domain import Basket, Recommendation, RecommendationPolicy, utc_now
from .ports import AcceptAllItems, BasketSource, ItemEligibility, RecommendationStore


@dataclass(frozen=True, slots=True)
class RunReport:
    version: str
    baskets_read: int
    baskets_used: int
    recommendations_published: int


class AffinityEngine:
    """Build directional recommendations from unique items in completed baskets."""

    def __init__(
        self,
        policy: RecommendationPolicy,
        eligibility: ItemEligibility | None = None,
    ) -> None:
        self._policy = policy
        self._eligibility = eligibility or AcceptAllItems()

    def generate(
        self,
        baskets: Iterable[Basket],
        *,
        generated_at: datetime | None = None,
    ) -> list[Recommendation]:
        context_totals: Counter[tuple[str, str]] = Counter()
        item_counts: Counter[tuple[str, str, str]] = Counter()
        pair_counts: Counter[tuple[str, str, str, str]] = Counter()

        for basket in baskets:
            eligible = tuple(
                item
                for item in basket.item_ids
                if self._eligibility.is_eligible(
                    tenant_id=basket.tenant_id,
                    location_id=basket.location_id,
                    item_id=item,
                )
            )
            if len(eligible) < 2:
                continue
            tenant, location = basket.context
            context_totals[(tenant, location)] += 1
            for item in eligible:
                item_counts[(tenant, location, item)] += 1
            for left, right in combinations(eligible, 2):
                pair_counts[(tenant, location, left, right)] += 1

        candidates: dict[tuple[str, str, str], list[tuple[str, int, float, float, float]]] = (
            defaultdict(list)
        )
        for (tenant, location, left, right), count in pair_counts.items():
            if count < self._policy.min_cooccurrence:
                continue
            basket_total = context_totals[(tenant, location)]
            support = count / basket_total
            for source, target in ((left, right), (right, left)):
                confidence = count / item_counts[(tenant, location, source)]
                target_probability = item_counts[(tenant, location, target)] / basket_total
                lift = confidence / target_probability
                if confidence >= self._policy.min_confidence and lift >= self._policy.min_lift:
                    candidates[(tenant, location, source)].append(
                        (target, count, support, confidence, lift)
                    )

        timestamp = generated_at or utc_now()
        output: list[Recommendation] = []
        for (tenant, location, source), rows in sorted(candidates.items()):
            # Quality metrics come first; ID is the stable final tie-breaker.
            ranked = sorted(rows, key=lambda row: (-row[1], -row[3], -row[4], row[0]))
            for rank, (target, count, support, confidence, lift) in enumerate(
                ranked[: self._policy.top_k], start=1
            ):
                output.append(
                    Recommendation(
                        tenant_id=tenant,
                        location_id=location,
                        item_id=source,
                        related_item_id=target,
                        rank=rank,
                        cooccurrence_count=count,
                        support=support,
                        confidence=confidence,
                        lift=lift,
                        generated_at=timestamp,
                    )
                )
        return output


class BuildRecommendations:
    def __init__(
        self,
        source: BasketSource,
        engine: AffinityEngine,
        store: RecommendationStore,
    ) -> None:
        self._source = source
        self._engine = engine
        self._store = store

    def execute(self, *, start: datetime, end: datetime) -> RunReport:
        if start >= end:
            raise ValueError("start must be earlier than end")
        baskets = list(self._source.read(start=start, end=end))
        usable = [basket for basket in baskets if len(basket.item_ids) >= 2]
        recommendations = self._engine.generate(usable)
        version = self._store.publish(recommendations)
        return RunReport(version, len(baskets), len(usable), len(recommendations))
