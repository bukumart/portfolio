import json
from pathlib import Path

from basket_affinity.cli import main


def test_cli_runs_example_end_to_end(tmp_path: Path, capsys) -> None:  # type: ignore[no-untyped-def]
    database = tmp_path / "output.db"
    exit_code = main(
        [
            "--input",
            "examples/baskets.csv",
            "--database",
            str(database),
            "--start",
            "2026-01-01T00:00:00Z",
            "--end",
            "2026-02-01T00:00:00Z",
            "--min-cooccurrence",
            "2",
        ]
    )

    report = json.loads(capsys.readouterr().out)
    assert exit_code == 0
    assert report["baskets_read"] == 5
    assert report["recommendations_published"] == 6
    assert database.exists()
