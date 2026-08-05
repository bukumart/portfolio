from datetime import UTC, datetime

from basket_affinity.domain import Basket, RecommendationPolicy
from basket_affinity.ports import SetBasedEligibility
from basket_affinity.service import AffinityEngine

NOW = datetime(2026, 1, 1, tzinfo=UTC)


def basket(identifier: str, *items: str, tenant: str = "t1", location: str = "l1") -> Basket:
    return Basket(identifier, tenant, location, NOW, items)


def test_generates_directional_metrics_and_deterministic_rank() -> None:
    engine = AffinityEngine(RecommendationPolicy(top_k=2, min_cooccurrence=1))

    rows = engine.generate(
        [basket("1", "a", "b"), basket("2", "a", "b", "c"), basket("3", "a", "c")],
        generated_at=NOW,
    )

    for_a = [row for row in rows if row.item_id == "a"]
    assert [(row.related_item_id, row.rank) for row in for_a] == [("b", 1), ("c", 2)]
    assert for_a[0].cooccurrence_count == 2
    assert for_a[0].support == 2 / 3
    assert for_a[0].confidence == 2 / 3
    assert for_a[0].lift == 1.0
    assert any(row.item_id == "b" and row.related_item_id == "a" for row in rows)


def test_isolates_tenants_and_locations() -> None:
    engine = AffinityEngine(RecommendationPolicy(min_cooccurrence=2))

    rows = engine.generate(
        [
            basket("1", "a", "b"),
            basket("2", "a", "b", tenant="t2"),
            basket("3", "a", "b", location="l2"),
        ],
        generated_at=NOW,
    )

    assert rows == []


def test_excludes_blocked_items_before_counting() -> None:
    eligibility = SetBasedEligibility({("t1", "l1", "restricted")})
    engine = AffinityEngine(RecommendationPolicy(min_cooccurrence=1), eligibility)

    rows = engine.generate([basket("1", "a", "restricted")], generated_at=NOW)

    assert rows == []


def test_duplicate_units_do_not_inflate_pair_counts() -> None:
    engine = AffinityEngine(RecommendationPolicy(min_cooccurrence=1))

    rows = engine.generate([basket("1", "a", "a", "b")], generated_at=NOW)

    assert {row.cooccurrence_count for row in rows} == {1}
