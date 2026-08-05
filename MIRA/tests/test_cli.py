import unittest

from mira.adapters.cli import _forecast, _rank


class CliAdapterTest(unittest.TestCase):
    def test_maps_rank_contract(self) -> None:
        result = _rank(
            {
                "candidates": [{"candidate_id": "A", "location": "north", "material_type": "type-a", "quantity": 10, "attributes": {"quality": 2}, "unit_cost": 5}],
                "scenario": {"scenario_id": "S1", "material_type": "type-a", "constraints": [{"attribute": "quality", "minimum": 1}], "criteria": [{"name": "quality", "weight": 1}]},
            }
        )
        self.assertEqual(result[0]["candidate_id"], "A")

    def test_serializes_forecast_dates(self) -> None:
        result = _forecast(
            {
                "observations": [{"observed_on": f"2026-01-0{day}", "value": 9 + day} for day in range(1, 4)],
                "start": "2026-01-04",
                "end": "2026-01-04",
            }
        )
        self.assertEqual(result[0]["forecast_on"], "2026-01-04")


if __name__ == "__main__":
    unittest.main()
