from __future__ import annotations

from mira.domain.errors import NoFeasibleAlternativeError, ValidationError
from mira.domain.models import AllocationScenario, MaterialCandidate, RankedAlternative


class RankingService:
    """Filter candidates and rank them with an explainable weighted utility model."""

    def rank(
        self, candidates: list[MaterialCandidate], scenario: AllocationScenario
    ) -> list[RankedAlternative]:
        feasible = [item for item in candidates if self._is_feasible(item, scenario)]
        if not feasible:
            raise NoFeasibleAlternativeError(
                f"no candidate is feasible for scenario {scenario.scenario_id}"
            )

        weights_total = sum(item.weight for item in scenario.criteria)
        ranges: dict[str, tuple[float, float]] = {}
        for criterion in scenario.criteria:
            values = [self._metric(item, criterion.name) for item in feasible]
            ranges[criterion.name] = (min(values), max(values))

        scored: list[tuple[MaterialCandidate, float, dict[str, float]]] = []
        for candidate in feasible:
            contributions: dict[str, float] = {}
            for criterion in scenario.criteria:
                value = self._metric(candidate, criterion.name)
                low, high = ranges[criterion.name]
                utility = 1.0 if high == low else (value - low) / (high - low)
                if criterion.direction == "minimize":
                    utility = 1.0 - utility
                contributions[criterion.name] = utility * criterion.weight / weights_total
            scored.append((candidate, sum(contributions.values()), contributions))

        scored.sort(key=lambda row: (-row[1], row[0].candidate_id))
        return [
            RankedAlternative(item.candidate_id, index, round(score, 6), contributions)
            for index, (item, score, contributions) in enumerate(scored, start=1)
        ]

    @staticmethod
    def _metric(candidate: MaterialCandidate, name: str) -> float:
        built_ins = {"quantity": candidate.quantity, "unit_cost": candidate.unit_cost}
        if name in built_ins:
            return built_ins[name]
        try:
            return candidate.attributes[name]
        except KeyError as error:
            raise ValidationError(
                f"candidate {candidate.candidate_id} is missing criterion {name}"
            ) from error

    @staticmethod
    def _is_feasible(candidate: MaterialCandidate, scenario: AllocationScenario) -> bool:
        if candidate.material_type != scenario.material_type or candidate.quantity <= 0:
            return False
        for constraint in scenario.constraints:
            value = candidate.attributes.get(constraint.attribute)
            if value is None:
                return False
            if constraint.minimum is not None and value < constraint.minimum:
                return False
            if constraint.maximum is not None and value > constraint.maximum:
                return False
        return True

