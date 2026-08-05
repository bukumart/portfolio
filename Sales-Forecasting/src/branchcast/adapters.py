"""CSV input and atomic filesystem output adapters."""

from __future__ import annotations

import csv
import json
import os
import tempfile
from dataclasses import asdict
from datetime import date, datetime, timezone
from pathlib import Path
from typing import Sequence

from .domain import DataContractError, Forecast, ModelMetric, Rejection, SalesObservation


class CsvSalesSource:
    REQUIRED = {"tenant_id", "branch_id", "sales_date", "gross_sales"}
    OPTIONAL = {"discounts", "refunds", "non_sales"}

    def __init__(self, path: Path) -> None:
        self.path = path

    def read(self) -> list[SalesObservation]:
        if not self.path.is_file():
            raise DataContractError(f"Input file does not exist: {self.path}")
        with self.path.open(newline="", encoding="utf-8-sig") as handle:
            reader = csv.DictReader(handle)
            columns = set(reader.fieldnames or [])
            missing = self.REQUIRED - columns
            if missing:
                raise DataContractError(f"Missing required columns: {', '.join(sorted(missing))}")
            records: list[SalesObservation] = []
            seen: set[tuple[str, str, date]] = set()
            for row_number, row in enumerate(reader, start=2):
                try:
                    tenant = row["tenant_id"].strip()
                    branch = row["branch_id"].strip()
                    day = date.fromisoformat(row["sales_date"].strip())
                    if not tenant or not branch:
                        raise ValueError("tenant_id and branch_id cannot be blank")
                    key = (tenant, branch, day)
                    if key in seen:
                        raise ValueError("duplicate tenant/branch/date")
                    seen.add(key)
                    values = {
                        name: self._number(row.get(name, "0"), name)
                        for name in ("gross_sales", "discounts", "refunds", "non_sales")
                    }
                    if any(values[name] < 0 for name in self.OPTIONAL):
                        raise ValueError("adjustment columns cannot be negative")
                    records.append(SalesObservation(tenant, branch, day, **values))
                except (TypeError, ValueError) as exc:
                    raise DataContractError(f"Invalid row {row_number}: {exc}") from exc
        if not records:
            raise DataContractError("Input file has no data rows")
        return records

    @staticmethod
    def _number(raw: str | None, field: str) -> float:
        text = (raw or "0").strip()
        try:
            value = float(text or "0")
        except ValueError as exc:
            raise ValueError(f"{field} must be numeric") from exc
        if value != value or value in (float("inf"), float("-inf")):
            raise ValueError(f"{field} must be finite")
        return value


class AtomicCsvPublisher:
    """Publishes a complete run directory, then atomically switches latest.json."""

    def __init__(self, root: Path) -> None:
        self.root = root

    def publish(
        self,
        forecasts: Sequence[Forecast],
        metrics: Sequence[ModelMetric],
        rejections: Sequence[Rejection],
        run_id: str,
    ) -> None:
        self.root.mkdir(parents=True, exist_ok=True)
        run_dir = self.root / f"run-{run_id}"
        if run_dir.exists():
            raise FileExistsError(f"Run already exists: {run_id}")
        staging = Path(tempfile.mkdtemp(prefix=f".{run_id}-", dir=self.root))
        try:
            self._write_csv(staging / "forecasts.csv", forecasts)
            self._write_csv(staging / "metrics.csv", metrics)
            self._write_csv(staging / "rejections.csv", rejections)
            manifest = {
                "run_id": run_id,
                "created_at": datetime.now(timezone.utc).isoformat(),
                "forecast_count": len(forecasts),
                "metric_count": len(metrics),
                "rejection_count": len(rejections),
                "status": "succeeded",
            }
            (staging / "manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
            os.replace(staging, run_dir)
            self._atomic_json(self.root / "latest.json", {**manifest, "path": run_dir.name})
        except Exception:
            for child in staging.glob("*"):
                child.unlink()
            if staging.exists():
                staging.rmdir()
            raise

    @staticmethod
    def _write_csv(path: Path, rows: Sequence[object]) -> None:
        if not rows:
            path.write_text("", encoding="utf-8")
            return
        data = [asdict(row) for row in rows]
        with path.open("w", newline="", encoding="utf-8") as handle:
            writer = csv.DictWriter(handle, fieldnames=list(data[0]))
            writer.writeheader()
            writer.writerows(data)

    @staticmethod
    def _atomic_json(path: Path, payload: dict[str, object]) -> None:
        temporary = path.with_suffix(".tmp")
        temporary.write_text(json.dumps(payload, indent=2), encoding="utf-8")
        os.replace(temporary, path)
