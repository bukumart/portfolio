from __future__ import annotations

import csv
import json
from collections.abc import Iterable
from datetime import datetime
from decimal import Decimal, InvalidOperation
from pathlib import Path

from metricforge.domain.errors import ContractViolation
from metricforge.domain.models import ActivityEvent, EventKind, RunWindow


class CsvEventSource:
    REQUIRED_COLUMNS = {"event_id", "tenant_id", "occurred_at", "kind"}

    def __init__(self, path: Path) -> None:
        self.path = path

    def read(self, window: RunWindow) -> Iterable[ActivityEvent]:
        try:
            handle = self.path.open(encoding="utf-8", newline="")
        except OSError as exc:
            raise ContractViolation(f"cannot read source file: {self.path}") from exc
        with handle:
            reader = csv.DictReader(handle)
            missing = self.REQUIRED_COLUMNS - set(reader.fieldnames or ())
            if missing:
                raise ContractViolation(f"CSV is missing columns: {', '.join(sorted(missing))}")
            for line_number, row in enumerate(reader, start=2):
                try:
                    dimensions = json.loads(row.get("dimensions") or "{}")
                    if not isinstance(dimensions, dict):
                        raise ValueError("dimensions must be a JSON object")
                    event = ActivityEvent(
                        event_id=row["event_id"],
                        tenant_id=row["tenant_id"],
                        occurred_at=datetime.fromisoformat(row["occurred_at"]),
                        kind=EventKind(row["kind"]),
                        amount=Decimal(row.get("amount") or "0"),
                        user_id=row.get("user_id") or None,
                        dimensions=dimensions,
                    )
                except (KeyError, ValueError, InvalidOperation, TypeError) as exc:
                    raise ContractViolation(f"invalid CSV row {line_number}: {exc}") from exc
                if window.contains(event.occurred_at):
                    yield event

