"""Use-case orchestration."""

from dataclasses import dataclass
from datetime import datetime

from .engine import aggregate
from .policy import RiskPolicy
from .ports import EventSource, SignalStore


@dataclass(frozen=True, slots=True)
class RunSummary:
    daily_signals: int
    actor_signals: int


class Pipeline:
    def __init__(self, source: EventSource, store: SignalStore, policy: RiskPolicy) -> None:
        self._source = source
        self._store = store
        self._policy = policy

    def run(self, start: datetime, end: datetime) -> RunSummary:
        if start.tzinfo is None or end.tzinfo is None:
            raise ValueError("pipeline boundaries must be timezone-aware")
        if start >= end:
            raise ValueError("start must be before end")
        daily, actors = aggregate(self._source.read(start, end), self._policy)
        self._store.replace_window(start, end, daily, actors)
        return RunSummary(len(daily), len(actors))
