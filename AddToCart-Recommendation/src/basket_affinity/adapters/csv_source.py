"""A documented, vendor-neutral CSV ingestion adapter."""

from __future__ import annotations

import csv
from datetime import datetime
from pathlib import Path

from ..domain import Basket


class CsvBasketSource:
    REQUIRED_COLUMNS = {
        "basket_id",
        "tenant_id",
        "location_id",
        "occurred_at",
        "item_id",
    }

    def __init__(self, path: Path) -> None:
        self._path = path

    def read(self, *, start: datetime, end: datetime):  # type: ignore[no-untyped-def]
        grouped: dict[tuple[str, str, str, datetime], list[str]] = {}
        with self._path.open(encoding="utf-8", newline="") as handle:
            reader = csv.DictReader(handle)
            missing = self.REQUIRED_COLUMNS - set(reader.fieldnames or ())
            if missing:
                raise ValueError(f"missing CSV columns: {', '.join(sorted(missing))}")
            for line_number, row in enumerate(reader, start=2):
                try:
                    occurred_at = datetime.fromisoformat(row["occurred_at"].replace("Z", "+00:00"))
                    if occurred_at.tzinfo is None:
                        raise ValueError("timestamp has no UTC offset")
                    key = (
                        row["basket_id"].strip(),
                        row["tenant_id"].strip(),
                        row["location_id"].strip(),
                        occurred_at,
                    )
                    item_id = row["item_id"].strip()
                    if not all(key[:3]) or not item_id:
                        raise ValueError("identifier is empty")
                except (KeyError, ValueError) as exc:
                    raise ValueError(f"invalid CSV row {line_number}: {exc}") from exc
                if start <= occurred_at < end:
                    grouped.setdefault(key, []).append(item_id)

        for (basket_id, tenant, location, occurred_at), items in sorted(grouped.items()):
            yield Basket(basket_id, tenant, location, occurred_at, tuple(items))
