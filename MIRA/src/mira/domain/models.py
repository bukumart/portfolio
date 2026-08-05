from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date
from math import isfinite
from types import MappingProxyType
from typing import Mapping

from mira.domain.errors import ValidationError


def _finite_non_negative(name: str, value: float) -> None:
    if not isfinite(value) or value < 0:
        raise ValidationError(f"{name} must be a finite, non-negative number")


@dataclass(frozen=True, slots=True)
class MaterialCandidate:
    candidate_id: str
    location: str
    material_type: str
    quantity: float
    attributes: Mapping[str, float]
    unit_cost: float

    def __post_init__(self) -> None:
        if not self.candidate_id.strip() or not self.material_type.strip():
            raise ValidationError("candidate_id and material_type are required")
        _finite_non_negative("quantity", self.quantity)
        _finite_non_negative("unit_cost", self.unit_cost)
        clean = dict(self.attributes)
        for name, value in clean.items():
            if not name.strip() or not isfinite(value):
                raise ValidationError("attribute names and values must be valid")
        object.__setattr__(self, "attributes", MappingProxyType(clean))


@dataclass(frozen=True, slots=True)
class RangeConstraint:
    attribute: str
    minimum: float | None = None
    maximum: float | None = None

    def __post_init__(self) -> None:
        if not self.attribute.strip():
            raise ValidationError("constraint attribute is required")
        if self.minimum is None and self.maximum is None:
            raise ValidationError("a constraint must define at least one boundary")
        if self.minimum is not None and self.maximum is not None and self.minimum > self.maximum:
            raise ValidationError("constraint minimum cannot exceed maximum")


@dataclass(frozen=True, slots=True)
class DecisionCriterion:
    name: str
    weight: float
    direction: str = "maximize"

    def __post_init__(self) -> None:
        if self.weight <= 0 or not isfinite(self.weight):
            raise ValidationError("criterion weight must be positive and finite")
        if self.direction not in {"maximize", "minimize"}:
            raise ValidationError("criterion direction must be maximize or minimize")


@dataclass(frozen=True, slots=True)
class AllocationScenario:
    scenario_id: str
    material_type: str
    constraints: tuple[RangeConstraint, ...]
    criteria: tuple[DecisionCriterion, ...]

    def __post_init__(self) -> None:
        if not self.scenario_id.strip() or not self.material_type.strip():
            raise ValidationError("scenario_id and material_type are required")
        if not self.criteria:
            raise ValidationError("at least one decision criterion is required")
        names = [item.name for item in self.criteria]
        if len(names) != len(set(names)):
            raise ValidationError("criterion names must be unique")


@dataclass(frozen=True, slots=True)
class RankedAlternative:
    candidate_id: str
    rank: int
    score: float
    contributions: Mapping[str, float]


@dataclass(frozen=True, slots=True)
class Observation:
    observed_on: date
    value: float

    def __post_init__(self) -> None:
        if not isfinite(self.value) or self.value <= 0:
            raise ValidationError("observation value must be positive and finite")


@dataclass(frozen=True, slots=True)
class ForecastPoint:
    forecast_on: date
    value: float
    lower_bound: float
    upper_bound: float
    metadata: Mapping[str, float | str] = field(default_factory=dict)

