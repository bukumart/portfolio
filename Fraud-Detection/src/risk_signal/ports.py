"""Application boundaries (ports) for replaceable infrastructure."""

from datetime import datetime
from typing import Iterable, Protocol, Sequence

from .domain import ActorSignal, DailySignal, TransactionEvent


class EventSource(Protocol):
    def read(self, start: datetime, end: datetime) -> Iterable[TransactionEvent]: ...


class SignalStore(Protocol):
    def replace_window(
        self,
        start: datetime,
        end: datetime,
        daily: Sequence[DailySignal],
        actors: Sequence[ActorSignal],
    ) -> None: ...
