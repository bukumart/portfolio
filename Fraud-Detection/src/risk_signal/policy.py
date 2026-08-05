"""Configurable and explainable risk scoring policy."""

from dataclasses import dataclass
from decimal import Decimal


@dataclass(frozen=True, slots=True)
class RiskPolicy:
    minimum_sales: Decimal = Decimal("100")
    exception_ratio_warning: Decimal = Decimal("0.05")
    exception_ratio_critical: Decimal = Decimal("0.15")
    long_session_seconds: int = 7_200
    long_session_count_warning: int = 2

    def __post_init__(self) -> None:
        if self.minimum_sales < 0:
            raise ValueError("minimum_sales cannot be negative")
        if not Decimal("0") <= self.exception_ratio_warning <= self.exception_ratio_critical:
            raise ValueError("ratio thresholds must be ordered and non-negative")
        if self.long_session_seconds <= 0 or self.long_session_count_warning <= 0:
            raise ValueError("session thresholds must be positive")
