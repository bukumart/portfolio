from __future__ import annotations

import csv
from collections.abc import Iterable, Iterator
from dataclasses import asdict
from datetime import date
from decimal import Decimal
from pathlib import Path

from mrp_planner.domain.models import (
    BomComponent,
    DemandForecast,
    InventoryPolicy,
    ItemKey,
    MaterialRequirement,
    Sale,
)


class CsvDataset:
    def __init__(self, directory: str | Path) -> None:
        self._directory = Path(directory)

    def _rows(self, filename: str) -> Iterator[dict[str, str]]:
        path = self._directory / filename
        if not path.is_file():
            raise FileNotFoundError(f"required input file not found: {path}")
        with path.open(encoding="utf-8", newline="") as stream:
            yield from csv.DictReader(stream)

    def sales(self) -> Iterator[Sale]:
        for row in self._rows("sales.csv"):
            yield Sale(
                ItemKey(row["organization_id"], row["location_id"], row["item_id"]),
                date.fromisoformat(row["business_date"]),
                Decimal(row["quantity"]),
            )

    def bom_components(self) -> Iterator[BomComponent]:
        for row in self._rows("bom.csv"):
            yield BomComponent(
                row["organization_id"],
                row["finished_item_id"],
                row["material_id"],
                Decimal(row["quantity_per_unit"]),
                Decimal(row.get("yield_factor") or "1"),
                Decimal(row.get("waste_factor") or "0"),
            )

    def inventory_policies(self) -> Iterator[InventoryPolicy]:
        for row in self._rows("inventory.csv"):
            yield InventoryPolicy(
                row["organization_id"],
                row["location_id"],
                row["material_id"],
                Decimal(row.get("on_hand") or "0"),
                Decimal(row.get("scheduled_receipts") or "0"),
                Decimal(row.get("safety_stock") or "0"),
                int(row.get("lead_time_days") or 0),
                Decimal(row.get("minimum_order_quantity") or "0"),
                Decimal(row.get("order_multiple") or "1"),
            )


class CsvResultWriter:
    def __init__(self, directory: str | Path) -> None:
        self._directory = Path(directory)

    def _write(self, filename: str, rows: Iterable[object]) -> None:
        materialized = [asdict(row) for row in rows]
        self._directory.mkdir(parents=True, exist_ok=True)
        if not materialized:
            return
        path = self._directory / filename
        with path.open("w", encoding="utf-8", newline="") as stream:
            writer = csv.DictWriter(stream, fieldnames=materialized[0].keys())
            writer.writeheader()
            for row in materialized:
                writer.writerow(row)

    def write_forecasts(self, rows: Iterable[DemandForecast]) -> None:
        flattened = (
            {
                "organization_id": row.key.organization_id,
                "location_id": row.key.location_id,
                "item_id": row.key.item_id,
                "demand_date": row.demand_date,
                "quantity": row.quantity,
                "method": row.method,
                "validation_mae": row.validation_mae,
            }
            for row in rows
        )
        materialized = list(flattened)
        self._directory.mkdir(parents=True, exist_ok=True)
        if materialized:
            path = self._directory / "forecasts.csv"
            with path.open("w", encoding="utf-8", newline="") as stream:
                writer = csv.DictWriter(stream, fieldnames=materialized[0].keys())
                writer.writeheader()
                writer.writerows(materialized)

    def write_requirements(self, rows: Iterable[MaterialRequirement]) -> None:
        self._write("material_requirements.csv", rows)

