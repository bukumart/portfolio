from __future__ import annotations

import argparse
import json
from dataclasses import asdict
from datetime import date
from pathlib import Path
from typing import Any

from mira.application.forecasting import ForecastService
from mira.application.ranking import RankingService
from mira.domain.errors import MiraError
from mira.domain.models import (
    AllocationScenario,
    DecisionCriterion,
    MaterialCandidate,
    Observation,
    RangeConstraint,
)


def _load(path: str) -> Any:
    with Path(path).open(encoding="utf-8") as stream:
        return json.load(stream)


def _rank(payload: dict[str, Any]) -> list[dict[str, Any]]:
    candidates = [MaterialCandidate(**item) for item in payload["candidates"]]
    raw = payload["scenario"]
    scenario = AllocationScenario(
        scenario_id=raw["scenario_id"],
        material_type=raw["material_type"],
        constraints=tuple(RangeConstraint(**item) for item in raw.get("constraints", [])),
        criteria=tuple(DecisionCriterion(**item) for item in raw["criteria"]),
    )
    return [asdict(item) for item in RankingService().rank(candidates, scenario)]


def _forecast(payload: dict[str, Any]) -> list[dict[str, Any]]:
    points = [
        Observation(date.fromisoformat(item["observed_on"]), float(item["value"]))
        for item in payload["observations"]
    ]
    result = ForecastService().forecast(
        points, date.fromisoformat(payload["start"]), date.fromisoformat(payload["end"])
    )
    return [{**asdict(item), "forecast_on": item.forecast_on.isoformat()} for item in result]


def main() -> None:
    parser = argparse.ArgumentParser(prog="mira")
    parser.add_argument("operation", choices=("rank", "forecast"))
    parser.add_argument("input", help="path to a JSON request")
    args = parser.parse_args()
    try:
        result = _rank(_load(args.input)) if args.operation == "rank" else _forecast(_load(args.input))
        print(json.dumps({"data": result}, indent=2))
    except (MiraError, KeyError, TypeError, ValueError) as error:
        parser.exit(2, f"error: {error}\n")


if __name__ == "__main__":
    main()
