"""Locale-aware, deterministic parsing of OCR lines."""

from __future__ import annotations

import re
from decimal import Decimal, InvalidOperation

from receipt_lens.domain import LineItem, OcrDocument, ReceiptTotals

_AMOUNT_AT_END = re.compile(
    r"(?P<amount>[-(]?(?:\d{1,3}(?:[.,\s]\d{3})+|\d+)(?:[.,]\d{2})?[)]?)\s*$"
)
_TOTAL_LABELS = {
    "subtotal": ("subtotal", "sub total"),
    "tax": ("tax", "vat", "ppn"),
    "discount": ("discount", "disc", "diskon"),
    "total": ("grand total", "amount due", "total"),
}
_CURRENCY_MARKERS = (("IDR", ("rp", "idr")), ("USD", ("$", "usd")), ("EUR", ("€", "eur")))


def parse_amount(raw: str, decimal_separator: str = "auto") -> Decimal:
    """Parse common decimal/thousands formats into a precise Decimal."""
    value = raw.strip().replace(" ", "")
    negative = value.startswith("-") or (value.startswith("(") and value.endswith(")"))
    value = value.strip("-()")
    if decimal_separator not in {"auto", ".", ","}:
        raise ValueError("decimal_separator must be 'auto', '.' or ','")

    separator = decimal_separator
    if separator == "auto":
        last_dot, last_comma = value.rfind("."), value.rfind(",")
        if last_dot >= 0 and last_comma >= 0:
            separator = "." if last_dot > last_comma else ","
        elif last_dot >= 0 or last_comma >= 0:
            found = "." if last_dot >= 0 else ","
            suffix_length = len(value) - value.rfind(found) - 1
            separator = found if suffix_length == 2 else ""
        else:
            separator = ""

    thousands = "," if separator == "." else "."
    normalized = value.replace(thousands, "") if thousands else value
    if separator:
        normalized = normalized.replace(separator, ".")
    normalized = normalized.replace(",", "").replace(".", "", normalized.count(".") - 1)
    try:
        amount = Decimal(normalized)
    except InvalidOperation as exc:
        raise ValueError(f"Invalid amount: {raw!r}") from exc
    return -amount if negative else amount


def infer_currency(text: str) -> str | None:
    lowered = text.lower()
    for currency, markers in _CURRENCY_MARKERS:
        if any(marker in lowered for marker in markers):
            return currency
    return None


class ReceiptParser:
    def __init__(self, *, decimal_separator: str = "auto") -> None:
        self.decimal_separator = decimal_separator

    def parse(
        self, document: OcrDocument
    ) -> tuple[str | None, str | None, tuple[LineItem, ...], ReceiptTotals]:
        merchant = next((line.text.strip() for line in document.lines if line.text.strip()), None)
        full_text = "\n".join(line.text for line in document.lines)
        currency = infer_currency(full_text)
        items: list[LineItem] = []
        totals: dict[str, Decimal | None] = {key: None for key in _TOTAL_LABELS}

        for line in document.lines:
            match = _AMOUNT_AT_END.search(line.text)
            if not match:
                continue
            prefix = line.text[: match.start()].strip(" .:-\t")
            if not prefix:
                continue
            try:
                amount = parse_amount(match.group("amount"), self.decimal_separator)
            except ValueError:
                continue
            lowered = prefix.lower()
            total_key = next(
                (
                    key
                    for key, labels in _TOTAL_LABELS.items()
                    if any(label in lowered for label in labels)
                ),
                None,
            )
            if total_key:
                totals[total_key] = amount
            else:
                items.append(LineItem(prefix, amount, confidence=line.confidence))

        return merchant, currency, tuple(items), ReceiptTotals(**totals)
