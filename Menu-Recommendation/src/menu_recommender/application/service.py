"""Recommendation generation use case."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta
from uuid import uuid4

from menu_recommender.application.ports import RecommendationSink, RunLedger, TransactionSource
from menu_recommender.domain.models import Audience
from menu_recommender.domain.scoring import rank_events


@dataclass(frozen=True, slots=True)
class RunSummary:
    run_id: str
    tenant_id: str
    published_rows: int
    skipped: bool = False


class GenerateRecommendations:
    def __init__(
        self,
        source: TransactionSource,
        sink: RecommendationSink,
        ledger: RunLedger,
        *,
        lookback_days: int,
        top_k: int,
        minimum_events: int,
    ) -> None:
        self.source = source
        self.sink = sink
        self.ledger = ledger
        self.lookback_days = lookback_days
        self.top_k = top_k
        self.minimum_events = minimum_events

    def execute(self, tenant_id: str, as_of: datetime, run_id: str | None = None) -> RunSummary:
        if as_of.tzinfo is None:
            raise ValueError("as_of must be timezone-aware")
        effective_run_id = run_id or str(uuid4())
        if not self.ledger.begin(tenant_id, effective_run_id, as_of):
            return RunSummary(effective_run_id, tenant_id, 0, skipped=True)

        try:
            start = as_of - timedelta(days=self.lookback_days)
            events = list(self.source.events(tenant_id, start, as_of))
            exclusions = self.source.excluded_items(tenant_id)
            rows = []
            for audience in Audience:
                rows.extend(
                    rank_events(
                        events,
                        audience=audience,
                        generated_at=as_of,
                        top_k=self.top_k,
                        minimum_events=self.minimum_events,
                        excluded_items=exclusions,
                    )
                )
            count = self.sink.replace_snapshot(tenant_id, as_of, rows)
            self.ledger.succeed(tenant_id, effective_run_id, count, as_of)
            return RunSummary(effective_run_id, tenant_id, count)
        except Exception as exc:
            self.ledger.fail(tenant_id, effective_run_id, str(exc)[:500], as_of)
            raise
