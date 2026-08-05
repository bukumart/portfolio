from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from datetime import UTC, date, datetime
from decimal import Decimal, InvalidOperation


class ContractError(ValueError):
    """Raised when a source record violates the public data contract."""


def required(row: Mapping[str, str], field: str) -> str:
    value = row.get(field, "").strip()
    if not value:
        raise ContractError(f"{field} is required")
    return value


def parse_timestamp(value: str) -> datetime:
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError as exc:
        raise ContractError(f"invalid ISO-8601 timestamp: {value}") from exc
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=UTC)
    return parsed.astimezone(UTC)


@dataclass(frozen=True, slots=True)
class Tenant:
    source_key: str
    name: str
    region: str | None

    @classmethod
    def parse(cls, row: Mapping[str, str]) -> Tenant:
        return cls(required(row, "tenant_key"), required(row, "name"), row.get("region") or None)


@dataclass(frozen=True, slots=True)
class Outlet:
    tenant_key: str
    source_key: str
    name: str
    city: str | None

    @classmethod
    def parse(cls, row: Mapping[str, str]) -> Outlet:
        return cls(
            required(row, "tenant_key"),
            required(row, "outlet_key"),
            required(row, "name"),
            row.get("city") or None,
        )


@dataclass(frozen=True, slots=True)
class Item:
    tenant_key: str
    source_key: str
    name: str
    category: str | None

    @classmethod
    def parse(cls, row: Mapping[str, str]) -> Item:
        return cls(
            required(row, "tenant_key"),
            required(row, "item_key"),
            required(row, "name"),
            row.get("category") or None,
        )


@dataclass(frozen=True, slots=True)
class Sale:
    event_id: str
    tenant_key: str
    outlet_key: str
    item_key: str
    occurred_at: datetime
    quantity: Decimal
    gross_amount: Decimal
    discount_amount: Decimal
    status: str

    @property
    def business_date(self) -> date:
        return self.occurred_at.date()

    @property
    def net_amount(self) -> Decimal:
        return self.gross_amount - self.discount_amount

    @classmethod
    def parse(cls, row: Mapping[str, str]) -> Sale:
        try:
            quantity = Decimal(required(row, "quantity"))
            gross = Decimal(required(row, "gross_amount"))
            discount = Decimal(row.get("discount_amount", "0") or "0")
        except InvalidOperation as exc:
            raise ContractError("sale measures must be decimal numbers") from exc
        status = required(row, "status").lower()
        if status not in {"completed", "voided"}:
            raise ContractError(f"unsupported sale status: {status}")
        if quantity <= 0 or gross < 0 or discount < 0 or discount > gross:
            raise ContractError("invalid quantity or monetary amounts")
        return cls(
            required(row, "event_id"),
            required(row, "tenant_key"),
            required(row, "outlet_key"),
            required(row, "item_key"),
            parse_timestamp(required(row, "occurred_at")),
            quantity,
            gross,
            discount,
            status,
        )
