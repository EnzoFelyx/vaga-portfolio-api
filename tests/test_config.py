from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.config import ConfigError, SettingsDep, load_settings
from app.main import create_app
from tests.settings import (
    FAKE_API_KEY,
    FAKE_HMAC_SECRET,
    FAKE_REDIS_TOKEN,
    FAKE_REDIS_URL,
    FAKE_TURNSTILE_KEY,
    fake_settings,
)

ORIGIN = "https://site.example"


@pytest.fixture
def clean_env(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> pytest.MonkeyPatch:
    """Ambiente sem ALLOWED_ORIGIN e sem .env (a pasta de trabalho é vazia), com chave falsa."""
    monkeypatch.chdir(tmp_path)
    monkeypatch.delenv("ALLOWED_ORIGIN", raising=False)
    for name in ("GEMINI_MODEL", "ENVIRONMENT", "ALLOW_ANY_COUNTRY"):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setenv("GEMINI_API_KEY", FAKE_API_KEY)
    monkeypatch.setenv("UPSTASH_REDIS_REST_URL", FAKE_REDIS_URL)
    monkeypatch.setenv("UPSTASH_REDIS_REST_TOKEN", FAKE_REDIS_TOKEN)
    monkeypatch.setenv("USAGE_HMAC_SECRET", FAKE_HMAC_SECRET)
    monkeypatch.setenv("TURNSTILE_SECRET_KEY", FAKE_TURNSTILE_KEY)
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


def test_load_settings_sem_chave_do_gemini_cita_so_o_nome_da_variavel(
    clean_env: pytest.MonkeyPatch,
) -> None:
    clean_env.setenv("ALLOWED_ORIGIN", ORIGIN)
    clean_env.setenv("OUTRA_VARIAVEL", "valor-secreto")
    clean_env.delenv("GEMINI_API_KEY")

    with pytest.raises(ConfigError) as error:
        load_settings()

    assert str(error.value) == "Configuração inválida: GEMINI_API_KEY"
    assert "valor-secreto" not in str(error.value)
    assert ORIGIN not in str(error.value)


@pytest.mark.parametrize("value", ["", "   ", "\t\n"], ids=["vazia", "espaços", "tab e quebra"])
def test_load_settings_com_chave_vazia_cita_so_o_nome_da_variavel(
    clean_env: pytest.MonkeyPatch, value: str
) -> None:
    clean_env.setenv("ALLOWED_ORIGIN", ORIGIN)
    clean_env.setenv("GEMINI_API_KEY", value)

    with pytest.raises(ConfigError) as error:
        load_settings()

    assert str(error.value) == "Configuração inválida: GEMINI_API_KEY"


def test_load_settings_sem_origem_nem_chave_cita_os_dois_nomes(
    clean_env: pytest.MonkeyPatch,
) -> None:
    clean_env.delenv("GEMINI_API_KEY")

    with pytest.raises(ConfigError) as error:
        load_settings()

    assert str(error.value) == "Configuração inválida: ALLOWED_ORIGIN, GEMINI_API_KEY"


def test_chave_do_gemini_nao_aparece_em_repr_nem_em_str() -> None:
    settings = fake_settings()

    assert FAKE_API_KEY not in repr(settings)
    assert FAKE_API_KEY not in str(settings)
    assert settings.gemini_api_key.get_secret_value() == FAKE_API_KEY


def test_modelo_do_gemini_tem_valor_padrao(clean_env: pytest.MonkeyPatch) -> None:
    clean_env.setenv("ALLOWED_ORIGIN", ORIGIN)

    assert load_settings().gemini_model == "gemini-3.5-flash-lite"


def test_modelo_do_gemini_pode_vir_do_ambiente(clean_env: pytest.MonkeyPatch) -> None:
    clean_env.setenv("ALLOWED_ORIGIN", ORIGIN)
    clean_env.setenv("GEMINI_MODEL", "outro-modelo")

    assert load_settings().gemini_model == "outro-modelo"


def test_por_padrao_o_ambiente_e_producao_e_o_pais_e_checado(
    clean_env: pytest.MonkeyPatch,
) -> None:
    clean_env.setenv("ALLOWED_ORIGIN", ORIGIN)

    settings = load_settings()

    assert settings.environment == "production"
    assert settings.allow_any_country is False


def test_allow_any_country_em_producao_falha_citando_so_o_nome(
    clean_env: pytest.MonkeyPatch,
) -> None:
    clean_env.setenv("ALLOWED_ORIGIN", ORIGIN)
    clean_env.setenv("ALLOW_ANY_COUNTRY", "true")

    with pytest.raises(ConfigError) as error:
        load_settings()

    assert str(error.value) == "Configuração inválida: ALLOW_ANY_COUNTRY"


@pytest.mark.parametrize("environment", ["Production", " PRODUCTION ", "prod", "staging"])
def test_allow_any_country_so_vale_em_ambiente_local(
    clean_env: pytest.MonkeyPatch, environment: str
) -> None:
    clean_env.setenv("ALLOWED_ORIGIN", ORIGIN)
    clean_env.setenv("ALLOW_ANY_COUNTRY", "true")
    clean_env.setenv("ENVIRONMENT", environment)

    with pytest.raises(ConfigError) as error:
        load_settings()

    assert str(error.value) == "Configuração inválida: ALLOW_ANY_COUNTRY"


def test_allow_any_country_fora_de_producao_e_aceito(clean_env: pytest.MonkeyPatch) -> None:
    clean_env.setenv("ALLOWED_ORIGIN", ORIGIN)
    clean_env.setenv("ALLOW_ANY_COUNTRY", "true")
    clean_env.setenv("ENVIRONMENT", "development")

    assert load_settings().allow_any_country is True


def test_create_app_without_allowed_origin_refuses_to_start(clean_env: pytest.MonkeyPatch) -> None:
    with pytest.raises(ConfigError, match="ALLOWED_ORIGIN"):
        create_app()


def test_settings_reach_routes_through_depends() -> None:
    app = create_app(fake_settings(ORIGIN))

    @app.get("/origin")
    def origin(settings: SettingsDep) -> dict[str, str]:
        return {"origin": settings.allowed_origin}

    assert TestClient(app).get("/origin").json() == {"origin": ORIGIN}
