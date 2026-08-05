import pytest

from menu_recommender.config import Settings


def test_settings_load_and_validate(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("MENU_REC_DATABASE_URL", "postgresql+psycopg://localhost/example")
    monkeypatch.setenv("MENU_REC_TOP_K", "3")

    settings = Settings.from_env()

    assert settings.top_k == 3
    assert settings.lookback_days == 90


def test_database_url_is_required(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("MENU_REC_DATABASE_URL", raising=False)
    with pytest.raises(ValueError, match="required"):
        Settings.from_env()
