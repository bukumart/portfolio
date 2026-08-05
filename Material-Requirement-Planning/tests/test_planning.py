from datetime import date
from decimal import Decimal

import pytest

from mrp_planner.application.planning import MaterialPlanningService
from mrp_planner.domain.models import (
    BomComponent,
    DemandForecast,
    InventoryPolicy,
    ItemKey,
)
from mrp_planner.domain.policies import round_order


def test_bom_explosion_and_inventory_netting() -> None:
    forecast = DemandForecast(
        ItemKey("org-1", "store-1", "meal-1"),
        date(2026, 8, 10),
        Decimal("10"),
        "recent_mean",
        None,
    )
    component = BomComponent(
        "org-1", "meal-1", "rice", Decimal("0.2"), waste_factor=Decimal("0.1")
    )
    policy = InventoryPolicy(
        "org-1",
        "store-1",
        "rice",
        on_hand=Decimal("1"),
        safety_stock=Decimal("0.5"),
        lead_time_days=2,
        minimum_order_quantity=Decimal("2"),
        order_multiple=Decimal("1"),
    )

    result = MaterialPlanningService().plan([forecast], [component], [policy])[0]

    assert result.gross_quantity == Decimal("2.20")
    assert result.planned_order_quantity == Decimal("2")
    assert result.projected_on_hand == Decimal("0.80")
    assert result.release_date == date(2026, 8, 8)


def test_demand_without_bom_produces_no_material_requirement() -> None:
    forecast = DemandForecast(
        ItemKey("org-1", "store-1", "unknown"),
        date(2026, 8, 10),
        Decimal("10"),
        "recent_mean",
        None,
    )

    assert MaterialPlanningService().plan([forecast], [], []) == []


def test_duplicate_bom_component_is_rejected() -> None:
    component = BomComponent("org-1", "meal-1", "rice", Decimal("1"))

    with pytest.raises(ValueError, match="duplicate BOM"):
        MaterialPlanningService().plan([], [component, component], [])


@pytest.mark.parametrize(
    ("quantity", "minimum", "multiple", "expected"),
    [
        ("0", "10", "5", "0"),
        ("3", "10", "5", "10"),
        ("11", "10", "5", "15"),
    ],
)
def test_order_rounding(quantity: str, minimum: str, multiple: str, expected: str) -> None:
    assert round_order(Decimal(quantity), Decimal(minimum), Decimal(multiple)) == Decimal(expected)

