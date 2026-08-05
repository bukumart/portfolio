from datetime import UTC, datetime

import pytest

from basket_affinity.domain import Basket, RecommendationPolicy


def test_basket_normalizes_duplicate_and_blank_items() -> None:
    basket = Basket("b1", "tenant", "shop", datetime.now(UTC), ("b", "a", "a", " "))

    assert basket.item_ids == ("a", "b")


def test_basket_rejects_naive_timestamp() -> None:
    with pytest.raises(ValueError, match="timezone-aware"):
        Basket("b1", "tenant", "shop", datetime(2026, 1, 1), ("a", "b"))


@pytest.mark.parametrize(
    "kwargs",
    [
        {"top_k": 0},
        {"min_cooccurrence": 0},
        {"min_confidence": -0.1},
        {"min_lift": -0.1},
    ],
)
def test_policy_rejects_invalid_thresholds(kwargs: dict[str, float]) -> None:
    with pytest.raises(ValueError):
        RecommendationPolicy(**kwargs)
