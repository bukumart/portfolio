from __future__ import annotations

import argparse
from datetime import date

from mrp_planner.application.pipeline import PlanningPipeline
from mrp_planner.config import PlanningConfig


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Forecast demand and calculate material needs")
    parser.add_argument("--input", required=True, help="directory containing input CSV files")
    parser.add_argument("--output", required=True, help="directory for generated CSV files")
    parser.add_argument("--as-of", type=date.fromisoformat, default=date.today())
    parser.add_argument("--horizon-days", type=int, default=28)
    return parser


def main() -> None:
    args = build_parser().parse_args()
    config = PlanningConfig(horizon_days=args.horizon_days)
    PlanningPipeline(config).run_csv(args.input, args.output, args.as_of)


if __name__ == "__main__":
    main()

