import unittest
from datetime import date

from mira.application.forecasting import ForecastService
from mira.domain.errors import ValidationError
from mira.domain.models import Observation


def history() -> list[Observation]:
    return [Observation(date(2026, 1, day), 98 + day * 2) for day in range(1, 5)]


class ForecastServiceTest(unittest.TestCase):
    def test_inclusive_range_and_ordered_bounds(self) -> None:
        result = ForecastService().forecast(history(), date(2026, 1, 5), date(2026, 1, 7))
        self.assertEqual(len(result), 3)
        self.assertEqual(result[0].forecast_on, date(2026, 1, 5))
        self.assertTrue(all(item.lower_bound <= item.value <= item.upper_bound for item in result))
        self.assertGreater(result[-1].value, result[0].value)

    def test_invalid_range_is_rejected(self) -> None:
        with self.assertRaises(ValidationError):
            ForecastService().forecast(history(), date(2026, 1, 5), date(2026, 1, 4))

    def test_duplicate_dates_are_rejected(self) -> None:
        with self.assertRaisesRegex(ValidationError, "unique"):
            ForecastService().forecast(
                history() + [Observation(date(2026, 1, 4), 107)],
                date(2026, 1, 5),
                date(2026, 1, 5),
            )


if __name__ == "__main__":
    unittest.main()
