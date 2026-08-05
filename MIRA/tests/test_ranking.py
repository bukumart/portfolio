import unittest

from mira.application.ranking import RankingService
from mira.domain.errors import NoFeasibleAlternativeError, ValidationError
from mira.domain.models import (
    AllocationScenario,
    DecisionCriterion,
    MaterialCandidate,
    RangeConstraint,
)


def candidate(candidate_id: str, grade: float, cost: float) -> MaterialCandidate:
    return MaterialCandidate(candidate_id, "north", "saprolite", 100, {"grade": grade}, cost)


def scenario() -> AllocationScenario:
    return AllocationScenario(
        "base",
        "saprolite",
        (RangeConstraint("grade", minimum=1.5),),
        (DecisionCriterion("grade", 2), DecisionCriterion("unit_cost", 1, "minimize")),
    )


class RankingServiceTest(unittest.TestCase):
    def test_filters_and_explains_scores(self) -> None:
        result = RankingService().rank(
            [candidate("best", 2, 30), candidate("costly", 1.8, 50), candidate("reject", 1, 1)],
            scenario(),
        )
        self.assertEqual([item.candidate_id for item in result], ["best", "costly"])
        self.assertAlmostEqual(result[0].score, 1.0)
        self.assertEqual(set(result[0].contributions), {"grade", "unit_cost"})

    def test_ties_use_stable_identifier(self) -> None:
        result = RankingService().rank([candidate("b", 2, 30), candidate("a", 2, 30)], scenario())
        self.assertEqual([item.candidate_id for item in result], ["a", "b"])

    def test_no_feasible_candidate_is_explicit(self) -> None:
        with self.assertRaises(NoFeasibleAlternativeError):
            RankingService().rank([candidate("low", 1, 20)], scenario())

    def test_missing_criterion_is_rejected(self) -> None:
        invalid = AllocationScenario("x", "saprolite", (), (DecisionCriterion("unknown", 1),))
        with self.assertRaisesRegex(ValidationError, "missing criterion"):
            RankingService().rank([candidate("a", 2, 30)], invalid)


if __name__ == "__main__":
    unittest.main()
