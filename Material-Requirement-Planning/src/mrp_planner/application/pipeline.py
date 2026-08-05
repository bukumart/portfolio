from __future__ import annotations

from datetime import date

from mrp_planner.application.forecasting import ForecastService
from mrp_planner.application.planning import MaterialPlanningService
from mrp_planner.config import PlanningConfig
from mrp_planner.infrastructure.csv_io import CsvDataset, CsvResultWriter


class PlanningPipeline:
    """Application facade that keeps I/O separate from business logic."""

    def __init__(self, config: PlanningConfig | None = None) -> None:
        self.config = config or PlanningConfig()
        self.forecasting = ForecastService(self.config)
        self.planning = MaterialPlanningService()

    def run_csv(self, input_directory: str, output_directory: str, as_of: date) -> None:
        dataset = CsvDataset(input_directory)
        forecasts = self.forecasting.forecast(dataset.sales(), as_of)
        requirements = self.planning.plan(
            forecasts, dataset.bom_components(), dataset.inventory_policies()
        )
        writer = CsvResultWriter(output_directory)
        writer.write_forecasts(forecasts)
        writer.write_requirements(requirements)

