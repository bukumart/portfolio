from __future__ import annotations

from decimal import Decimal, ROUND_CEILING


def round_order(quantity: Decimal, minimum: Decimal, multiple: Decimal) -> Decimal:
    """Apply MOQ and pack-size constraints to a positive net requirement."""
    if quantity <= 0:
        return Decimal("0")
    constrained = max(quantity, minimum)
    packs = (constrained / multiple).to_integral_value(rounding=ROUND_CEILING)
    return packs * multiple

