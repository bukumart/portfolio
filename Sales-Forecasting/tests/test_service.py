import unittest
from datetime import date, timedelta
from pathlib import Path

from branchcast.config import Settings
from branchcast.domain import NegativeForecastPolicy, SalesObservation
from branchcast.service import ForecastingService


def settings(**overrides):
    values = dict(
        input_path=Path("unused.csv"), output_directory=Path("unused"),
        forecast_horizon_days=5, minimum_history_days=21, minimum_observed_days=14,
        activity_window_days=7, validation_days=7, season_length_days=7,
        negative_forecast_policy=NegativeForecastPolicy.FLOOR_ZERO,
    )
    values.update(overrides)
    return Settings(**values)


class ForecastingServiceTest(unittest.TestCase):
    def test_selects_model_and_forecasts_each_eligible_branch(self):
        start = date(2026, 1, 1)
        rows = [SalesObservation("tenant", "branch", start + timedelta(days=i), 100 + i) for i in range(28)]
        forecasts, metrics, rejections = ForecastingService(settings()).forecast(rows, start + timedelta(days=27))
        self.assertEqual(len(forecasts), 5)
        self.assertEqual(sum(metric.selected for metric in metrics), 1)
        self.assertEqual(rejections, [])
        self.assertTrue(all(item.predicted_net_sales >= 0 for item in forecasts))

    def test_fills_internal_missing_days_with_zero(self):
        start = date(2026, 1, 1)
        rows = [SalesObservation("t", "b", start + timedelta(days=i), 100) for i in range(28) if i != 10]
        forecasts, _, rejections = ForecastingService(settings()).forecast(rows, start + timedelta(days=27))
        self.assertEqual(len(forecasts), 5)
        self.assertFalse(rejections)

    def test_rejects_inactive_series_without_failing_other_tenants(self):
        start = date(2026, 1, 1)
        rows = [SalesObservation("tenant", "branch", start + timedelta(days=i), 100 if i < 10 else 0) for i in range(28)]
        forecasts, metrics, rejections = ForecastingService(settings()).forecast(rows, start + timedelta(days=27))
        self.assertFalse(forecasts)
        self.assertFalse(metrics)
        self.assertRegex(rejections[0].reason, "inactive")


if __name__ == "__main__":
    unittest.main()

