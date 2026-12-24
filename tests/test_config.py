from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.config import ConfigError, SettingsDep, load_settings
from app.main import create_app
from tests.settings import FAKE_API_KEY, fake_settings

ORIGIN = "https://site.example"


@pytest.fixture
def clean_env(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> pytest.MonkeyPatch:
    """Ambiente sem ALLOWED_ORIGIN e sem .env (a pasta de trabalho é vazia), com chave falsa."""
    monkeypatch.chdir(tmp_path)
    monkeypatch.delenv("ALLOWED_ORIGIN", raising=False)
    monkeypatch.setenv("ANTHROPIC_API_KEY", FAKE_API_KEY)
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


def test_load_settings_sem_chave_da_anthropic_cita_so_o_nome_da_variavel(
    clean_env: pytest.MonkeyPatch,
) -> None:
    clean_env.setenv("ALLOWED_ORIGIN", ORIGIN)
    clean_env.setenv("OUTRA_VARIAVEL", "valor-secreto")
    clean_env.delenv("ANTHROPIC_API_KEY")

    with pytest.raises(ConfigError) as error:
        load_settings()

    assert str(error.value) == "Configuração inválida: ANTHROPIC_API_KEY"
    assert "valor-secreto" not in str(error.value)
    assert ORIGIN not in str(error.value)


@pytest.mark.parametrize("value", ["", "   ", "\t\n"], ids=["vazia", "espaços", "tab e quebra"])
def test_load_settings_com_chave_vazia_cita_so_o_nome_da_variavel(
    clean_env: pytest.MonkeyPatch, value: str
) -> None:
    clean_env.setenv("ALLOWED_ORIGIN", ORIGIN)
    clean_env.setenv("ANTHROPIC_API_KEY", value)

    with pytest.raises(ConfigError) as error:
        load_settings()

    assert str(error.value) == "Configuração inválida: ANTHROPIC_API_KEY"


def test_load_settings_sem_origem_nem_chave_cita_os_dois_nomes(
    clean_env: pytest.MonkeyPatch,
) -> None:
    clean_env.delenv("ANTHROPIC_API_KEY")

    with pytest.raises(ConfigError) as error:
        load_settings()

    assert str(error.value) == "Configuração inválida: ALLOWED_ORIGIN, ANTHROPIC_API_KEY"


def test_chave_da_anthropic_nao_aparece_em_repr_nem_em_str() -> None:
    settings = fake_settings()

    assert FAKE_API_KEY not in repr(settings)
    assert FAKE_API_KEY not in str(settings)
    assert settings.anthropic_api_key.get_secret_value() == FAKE_API_KEY


def test_modelo_da_anthropic_tem_valor_padrao(clean_env: pytest.MonkeyPatch) -> None:
    clean_env.setenv("ALLOWED_ORIGIN", ORIGIN)
    clean_env.delenv("ANTHROPIC_MODEL", raising=False)

    assert load_settings().anthropic_model == "claude-haiku-5-5"


def test_modelo_da_anthropic_pode_vir_do_ambiente(clean_env: pytest.MonkeyPatch) -> None:
    clean_env.setenv("ALLOWED_ORIGIN", ORIGIN)
    clean_env.setenv("ANTHROPIC_MODEL", "outro-modelo")

    assert load_settings().anthropic_model == "outro-modelo"


def test_create_app_without_allowed_origin_refuses_to_start(clean_env: pytest.MonkeyPatch) -> None:
    with pytest.raises(ConfigError, match="ALLOWED_ORIGIN"):
        create_app()


def test_settings_reach_routes_through_depends() -> None:
    app = create_app(fake_settings(ORIGIN))

    @app.get("/origin")
    def origin(settings: SettingsDep) -> dict[str, str]:
        return {"origin": settings.allowed_origin}

    assert TestClient(app).get("/origin").json() == {"origin": ORIGIN}
