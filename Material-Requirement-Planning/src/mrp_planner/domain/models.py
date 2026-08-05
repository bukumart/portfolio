from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from decimal import Decimal


def _not_blank(value: str, field: str) -> None:
    if not value.strip():
        raise ValueError(f"{field} cannot be blank")


def _non_negative(value: Decimal, field: str) -> None:
    if value < 0:
        raise ValueError(f"{field} cannot be negative")


@dataclass(frozen=True, slots=True)
class ItemKey:
    organization_id: str
    location_id: str
    item_id: str

    def __post_init__(self) -> None:
        for field in ("organization_id", "location_id", "item_id"):
            _not_blank(getattr(self, field), field)


@dataclass(frozen=True, slots=True)
class Sale:
    key: ItemKey
    business_date: date
    quantity: Decimal

    def __post_init__(self) -> None:
        _non_negative(self.quantity, "quantity")


@dataclass(frozen=True, slots=True)
class DemandForecast:
    key: ItemKey
    demand_date: date
    quantity: Decimal
    method: str
    validation_mae: Decimal | None

    def __post_init__(self) -> None:
        _non_negative(self.quantity, "quantity")
        _not_blank(self.method, "method")


@dataclass(frozen=True, slots=True)
class BomComponent:
    organization_id: str
    finished_item_id: str
    material_id: str
    quantity_per_unit: Decimal
    yield_factor: Decimal = Decimal("1")
    waste_factor: Decimal = Decimal("0")

    def __post_init__(self) -> None:
        for field in ("organization_id", "finished_item_id", "material_id"):
            _not_blank(getattr(self, field), field)
        if self.quantity_per_unit <= 0:
            raise ValueError("quantity_per_unit must be greater than zero")
        if not Decimal("0") < self.yield_factor <= Decimal("1"):
            raise ValueError("yield_factor must be in the interval (0, 1]")
        _non_negative(self.waste_factor, "waste_factor")


@dataclass(frozen=True, slots=True)
class InventoryPolicy:
    organization_id: str
    location_id: str
    material_id: str
    on_hand: Decimal = Decimal("0")
    scheduled_receipts: Decimal = Decimal("0")
    safety_stock: Decimal = Decimal("0")
    lead_time_days: int = 0
    minimum_order_quantity: Decimal = Decimal("0")
    order_multiple: Decimal = Decimal("1")

    def __post_init__(self) -> None:
        for field in ("organization_id", "location_id", "material_id"):
            _not_blank(getattr(self, field), field)
        for field in (
            "on_hand",
            "scheduled_receipts",
            "safety_stock",
            "minimum_order_quantity",
        ):
            _non_negative(getattr(self, field), field)
        if self.lead_time_days < 0:
            raise ValueError("lead_time_days cannot be negative")
        if self.order_multiple <= 0:
            raise ValueError("order_multiple must be greater than zero")


@dataclass(frozen=True, slots=True)
class MaterialRequirement:
    organization_id: str
    location_id: str
    material_id: str
    requirement_date: date
    release_date: date
    gross_quantity: Decimal
    planned_order_quantity: Decimal
    projected_on_hand: Decimal

