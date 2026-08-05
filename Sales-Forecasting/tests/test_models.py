import unittest
from datetime import date, timedelta

from branchcast.domain import DailyValue
from branchcast.models import LinearTrend, SeasonalNaive, WeekdayMean


class ModelsTest(unittest.TestCase):
    def setUp(self):
        start = date(2026, 1, 5)
        self.series = [DailyValue(start + timedelta(days=i), float(100 + i + (i % 7) * 10)) for i in range(28)]

    def test_seasonal_naive_repeats_last_season(self):
        future = [self.series[-1].day + timedelta(days=i) for i in range(1, 8)]
        result = SeasonalNaive(7).fit(self.series).predict(future)
        self.assertEqual(result, [item.value for item in self.series[-7:]])

    def test_weekday_mean_maps_by_calendar_weekday(self):
        model = WeekdayMean().fit(self.series)
        monday = date(2026, 2, 2)
        self.assertAlmostEqual(model.predict([monday])[0], sum(item.value for item in self.series[::7]) / 4)

    def test_linear_trend_projects_upward(self):
        plain = [DailyValue(date(2026, 1, 1) + timedelta(days=i), float(i * 2)) for i in range(20)]
        prediction = LinearTrend().fit(plain).predict([date(2026, 1, 21)])[0]
        self.assertAlmostEqual(prediction, 40.0)


if __name__ == "__main__":
    unittest.main()

