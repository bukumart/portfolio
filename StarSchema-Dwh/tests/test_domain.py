from decimal import Decimal

import pytest

from tenant_warehouse.domain import ContractError, Sale


def valid_sale() -> dict[str, str]:
    return {
        "event_id": "event-1",
        "tenant_key": "tenant-1",
        "outlet_key": "outlet-1",
        "item_key": "item-1",
        "occurred_at": "2026-01-02T03:04:05Z",
        "quantity": "2",
        "gross_amount": "100.00",
        "discount_amount": "10.00",
        "status": "completed",
    }


def test_sale_computes_net_amount() -> None:
    sale = Sale.parse(valid_sale())
    assert sale.net_amount == Decimal("90.00")
    assert sale.business_date.isoformat() == "2026-01-02"


@pytest.mark.parametrize(
    ("field", "value"),
    [("quantity", "0"), ("gross_amount", "-1"), ("discount_amount", "101")],
)
def test_sale_rejects_invalid_measures(field: str, value: str) -> None:
    row = valid_sale()
    row[field] = value
    with pytest.raises(ContractError):
        Sale.parse(row)


def test_sale_rejects_unknown_status() -> None:
    row = valid_sale()
    row["status"] = "pending"
    with pytest.raises(ContractError, match="unsupported"):
        Sale.parse(row)
