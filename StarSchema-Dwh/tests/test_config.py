from pathlib import Path

import pytest

from tenant_warehouse.config import Settings


def test_loads_example_configuration() -> None:
    settings = Settings.from_toml(Path("config/example.toml"))
    assert settings.lookback_days == 3
    assert settings.currency == "IDR"


def test_rejects_negative_lookback(tmp_path: Path) -> None:
    config = tmp_path / "config.toml"
    config.write_text(
        '[pipeline]\nlookback_days=-1\n[source]\nkind="csv"\npath="input"\n'
        '[warehouse]\nurl="sqlite:///test.db"\n',
        encoding="utf-8",
    )
    with pytest.raises(ValueError, match="non-negative"):
        Settings.from_toml(config)
