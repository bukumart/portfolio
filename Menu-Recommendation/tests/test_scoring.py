from datetime import UTC, datetime, timedelta
from decimal import Decimal

import pytest

from menu_recommender.domain.models import Audience, PurchaseEvent
from menu_recommender.domain.scoring import ScoreWeights, rank_events

NOW = datetime(2026, 1, 20, 12, tzinfo=UTC)


def event(
    order: str,
    item: str,
    *,
    days_ago: int = 1,
    quantity: int = 1,
    customer: str | None = "customer-a",
) -> PurchaseEvent:
    return PurchaseEvent(
        tenant_id="tenant-a",
        order_id=order,
        occurred_at=NOW - timedelta(days=days_ago),
        location_id="location-a",
        item_id=item,
        quantity=quantity,
        net_amount=Decimal("10.00"),
        customer_key=customer,
    )


def test_frequency_and_quantity_produce_stable_ranking() -> None:
    events = [
        event("o1", "popular", quantity=2),
        event("o2", "popular", quantity=2),
        event("o3", "popular", quantity=2),
        event("o4", "other"),
        event("o5", "other"),
    ]

    result = rank_events(
        events,
        audience=Audience.LOCATION,
        generated_at=NOW,
        top_k=2,
        minimum_events=2,
    )

    assert [(row.item_id, row.rank) for row in result] == [("popular", 1), ("other", 2)]
    assert all(0 <= row.score <= 1 for row in result)


def test_customer_output_omits_anonymous_and_excluded_events() -> None:
    events = [
        event("o1", "allowed"),
        event("o2", "allowed"),
        event("o3", "blocked"),
        event("o4", "blocked"),
        event("o5", "anonymous", customer=None),
        event("o6", "anonymous", customer=None),
    ]

    result = rank_events(
        events,
        audience=Audience.CUSTOMER,
        generated_at=NOW,
        top_k=5,
        minimum_events=2,
        excluded_items=frozenset({"blocked"}),
    )

    assert [row.item_id for row in result] == ["allowed"]
    assert result[0].subject_id == "customer-a"


def test_future_events_are_ignored_and_equal_scores_tie_break_by_item() -> None:
    events = [
        event("o1", "b"),
        event("o2", "b"),
        event("o3", "a"),
        event("o4", "a"),
        PurchaseEvent(
            tenant_id="tenant-a",
            order_id="future",
            occurred_at=NOW + timedelta(days=1),
            location_id="location-a",
            item_id="future",
            quantity=100,
            net_amount=Decimal("100"),
        ),
    ]

    result = rank_events(
        events,
        audience=Audience.LOCATION,
        generated_at=NOW,
        top_k=5,
        minimum_events=2,
    )

    assert [row.item_id for row in result] == ["a", "b"]


def test_invalid_weights_are_rejected() -> None:
    with pytest.raises(ValueError, match="sum to one"):
        ScoreWeights(frequency=0.5, quantity=0.5, freshness=0.5)


def test_event_requires_timezone_and_positive_quantity() -> None:
    with pytest.raises(ValueError, match="timezone-aware"):
        PurchaseEvent("t", "o", datetime(2026, 1, 1), "l", "i", 1, Decimal("1"))
    with pytest.raises(ValueError, match="quantity"):
        event("o1", "item", quantity=0)
