from datetime import UTC, datetime

import pytest

from basket_affinity.domain import Basket, RecommendationPolicy
from basket_affinity.service import AffinityEngine, BuildRecommendations

NOW = datetime(2026, 1, 1, tzinfo=UTC)


class Source:
    def read(self, *, start: datetime, end: datetime):  # type: ignore[no-untyped-def]
        yield Basket("1", "t", "l", NOW, ("a", "b"))
        yield Basket("2", "t", "l", NOW, ("a",))


class Store:
    def __init__(self) -> None:
        self.rows = []

    def publish(self, recommendations):  # type: ignore[no-untyped-def]
        self.rows = recommendations
        return "version-1"


def test_workflow_reports_input_and_output_counts() -> None:
    store = Store()
    workflow = BuildRecommendations(
        Source(), AffinityEngine(RecommendationPolicy(min_cooccurrence=1)), store
    )

    report = workflow.execute(start=NOW, end=datetime(2026, 2, 1, tzinfo=UTC))

    assert report.version == "version-1"
    assert report.baskets_read == 2
    assert report.baskets_used == 1
    assert report.recommendations_published == 2


def test_workflow_rejects_empty_window() -> None:
    workflow = BuildRecommendations(Source(), AffinityEngine(RecommendationPolicy()), Store())

    with pytest.raises(ValueError, match="earlier"):
        workflow.execute(start=NOW, end=NOW)
