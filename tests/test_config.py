from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.config import ConfigError, Settings, SettingsDep, load_settings
from app.main import create_app

ORIGIN = "https://site.example"


@pytest.fixture
def clean_env(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> pytest.MonkeyPatch:
    """Ambiente sem ALLOWED_ORIGIN e sem .env (a pasta de trabalho é vazia)."""
    monkeypatch.chdir(tmp_path)
    monkeypatch.delenv("ALLOWED_ORIGIN", raising=False)
    return monkeypatch


def test_load_settings_reads_allowed_origin_from_env(clean_env: pytest.MonkeyPatch) -> None:
    clean_env.setenv("ALLOWED_ORIGIN", ORIGIN)

    assert load_settings().allowed_origin == ORIGIN


@pytest.mark.parametrize("value", ["", "*", "https://site.example/", "site.example", "ftp://a.b"])
def test_load_settings_rejects_invalid_origin_without_echoing_it(
    clean_env: pytest.MonkeyPatch, value: str
) -> None:
    clean_env.setenv("ALLOWED_ORIGIN", value)

    with pytest.raises(ConfigError) as error:
        load_settings()

    assert str(error.value) == "Configuração inválida: ALLOWED_ORIGIN"


def test_load_settings_without_allowed_origin_names_only_the_variable(
    clean_env: pytest.MonkeyPatch,
) -> None:
    clean_env.setenv("OUTRA_VARIAVEL", "valor-secreto")

    with pytest.raises(ConfigError) as error:
        load_settings()

    assert "ALLOWED_ORIGIN" in str(error.value)
    assert "valor-secreto" not in str(error.value)


def test_create_app_without_allowed_origin_refuses_to_start(clean_env: pytest.MonkeyPatch) -> None:
    with pytest.raises(ConfigError, match="ALLOWED_ORIGIN"):
        create_app()


def test_settings_reach_routes_through_depends() -> None:
    app = create_app(Settings(allowed_origin=ORIGIN))

    @app.get("/origin")
    def origin(settings: SettingsDep) -> dict[str, str]:
        return {"origin": settings.allowed_origin}

    assert TestClient(app).get("/origin").json() == {"origin": ORIGIN}
