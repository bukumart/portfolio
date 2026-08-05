"""Immutable domain objects for structured receipt data."""

from __future__ import annotations

from dataclasses import asdict, dataclass
from decimal import Decimal
from typing import Any


@dataclass(frozen=True, slots=True)
class TextLine:
    text: str
    confidence: float | None = None


@dataclass(frozen=True, slots=True)
class OcrDocument:
    lines: tuple[TextLine, ...]
    mean_confidence: float | None = None


@dataclass(frozen=True, slots=True)
class LineItem:
    description: str
    amount: Decimal
    quantity: Decimal | None = None
    confidence: float | None = None


@dataclass(frozen=True, slots=True)
class ReceiptTotals:
    subtotal: Decimal | None = None
    tax: Decimal | None = None
    discount: Decimal | None = None
    total: Decimal | None = None


@dataclass(frozen=True, slots=True)
class Receipt:
    source: str
    merchant: str | None
    currency: str | None
    items: tuple[LineItem, ...]
    totals: ReceiptTotals
    raw_text: str
    ocr_confidence: float | None
    warnings: tuple[str, ...] = ()

    def to_dict(self) -> dict[str, Any]:
        """Return a JSON-safe representation without losing decimal precision."""

        def encode(value: Any) -> Any:
            if isinstance(value, Decimal):
                return str(value)
            if isinstance(value, dict):
                return {key: encode(item) for key, item in value.items()}
            if isinstance(value, (list, tuple)):
                return [encode(item) for item in value]
            return value

        return encode(asdict(self))

