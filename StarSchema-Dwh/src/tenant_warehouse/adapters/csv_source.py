from __future__ import annotations

import csv
from collections.abc import Callable, Iterable
from datetime import datetime
from pathlib import Path
from typing import TypeVar

from ..domain import Item, Outlet, Sale, Tenant

T = TypeVar("T")


class CsvSource:
    """Reference adapter for portable files; replace it behind the Source port in production."""

    def __init__(self, root: Path) -> None:
        self.root = root

    def _read(self, filename: str, parser: Callable[[dict[str, str]], T]) -> Iterable[T]:
        with (self.root / filename).open(encoding="utf-8", newline="") as stream:
            yield from (parser(row) for row in csv.DictReader(stream))

    def tenants(self) -> Iterable[Tenant]:
        return self._read("tenants.csv", Tenant.parse)

    def outlets(self) -> Iterable[Outlet]:
        return self._read("outlets.csv", Outlet.parse)

    def items(self) -> Iterable[Item]:
        return self._read("items.csv", Item.parse)

    def sales(self, changed_since: datetime | None) -> Iterable[Sale]:
        records = self._read("sales.csv", Sale.parse)
        return (
            sale for sale in records if changed_since is None or sale.occurred_at >= changed_since
        )
