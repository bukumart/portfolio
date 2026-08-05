"""Portable CSV input adapter for batch ingestion and demonstrations."""

import csv
from datetime import datetime
from decimal import Decimal
from pathlib import Path
from typing import Iterable

from ..domain import EventKind, TransactionEvent


class CsvEventSource:
    def __init__(self, path: Path) -> None:
        self._path = path

    def read(self, start: datetime, end: datetime) -> Iterable[TransactionEvent]:
        with self._path.open(newline="", encoding="utf-8") as stream:
            for line, row in enumerate(csv.DictReader(stream), start=2):
                try:
                    event = TransactionEvent(
                        event_id=row["event_id"],
                        tenant_id=row["tenant_id"],
                        location_id=row["location_id"],
                        occurred_at=datetime.fromisoformat(row["occurred_at"]),
                        kind=EventKind(row["kind"]),
                        amount=Decimal(row["amount"]),
                        actor_id=row.get("actor_id") or None,
                        session_seconds=int(row["session_seconds"])
                        if row.get("session_seconds")
                        else None,
                    )
                except (KeyError, ValueError) as exc:
                    raise ValueError(f"invalid CSV record at line {line}: {exc}") from exc
                if start <= event.normalized_time < end:
                    yield event
