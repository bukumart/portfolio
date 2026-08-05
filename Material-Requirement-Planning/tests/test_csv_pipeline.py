import csv
from datetime import date, timedelta
from pathlib import Path

from mrp_planner.application.pipeline import PlanningPipeline
from mrp_planner.config import PlanningConfig


def _write(path: Path, header: list[str], rows: list[list[str]]) -> None:
    with path.open("w", newline="", encoding="utf-8") as stream:
        writer = csv.writer(stream)
        writer.writerow(header)
        writer.writerows(rows)


def test_csv_pipeline_writes_forecast_and_material_plan(tmp_path: Path) -> None:
    as_of = date(2026, 7, 31)
    input_dir = tmp_path / "input"
    output_dir = tmp_path / "output"
    input_dir.mkdir()
    _write(
        input_dir / "sales.csv",
        ["organization_id", "location_id", "item_id", "business_date", "quantity"],
        [
            ["org-1", "store-1", "meal-1", str(as_of - timedelta(days=i)), "4"]
            for i in range(30)
        ],
    )
    _write(
        input_dir / "bom.csv",
        ["organization_id", "finished_item_id", "material_id", "quantity_per_unit"],
        [["org-1", "meal-1", "ingredient-1", "2"]],
    )
    _write(
        input_dir / "inventory.csv",
        ["organization_id", "location_id", "material_id", "on_hand"],
        [["org-1", "store-1", "ingredient-1", "1"]],
    )

    PlanningPipeline(PlanningConfig(horizon_days=2)).run_csv(input_dir, output_dir, as_of)

    assert len((output_dir / "forecasts.csv").read_text().splitlines()) == 3
    assert len((output_dir / "material_requirements.csv").read_text().splitlines()) == 3

