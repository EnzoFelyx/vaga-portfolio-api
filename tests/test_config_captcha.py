from pathlib import Path

import pytest

from app.config import ConfigError, load_settings
from tests.settings import (
    FAKE_API_KEY,
    FAKE_HMAC_SECRET,
    FAKE_REDIS_TOKEN,
    FAKE_REDIS_URL,
    FAKE_TURNSTILE_KEY,
)

KEY = "TURNSTILE_SECRET_KEY"
EXPECTED_ERROR = f"Configuração inválida: {KEY}"


@pytest.fixture
def env(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> pytest.MonkeyPatch:
    """Ambiente sem .env e sem a chave do captcha. A contagem já está completa, para o teste
    isolar só o captcha."""
    monkeypatch.chdir(tmp_path)
    for name in ("GEMINI_MODEL", "ENVIRONMENT", "ALLOW_ANY_COUNTRY", KEY):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setenv("ALLOWED_ORIGIN", "https://site.example")
    monkeypatch.setenv("GEMINI_API_KEY", FAKE_API_KEY)
    monkeypatch.setenv("UPSTASH_REDIS_REST_URL", FAKE_REDIS_URL)
    monkeypatch.setenv("UPSTASH_REDIS_REST_TOKEN", FAKE_REDIS_TOKEN)
    monkeypatch.setenv("USAGE_HMAC_SECRET", FAKE_HMAC_SECRET)
    return monkeypatch


@pytest.mark.parametrize("environment", [None, "production", "staging", "prod", "devel", ""])
def test_fora_de_ambiente_local_a_variavel_ausente_e_citada_pelo_nome(
    env: pytest.MonkeyPatch, environment: str | None
) -> None:
    if environment is not None:
        env.setenv("ENVIRONMENT", environment)

    with pytest.raises(ConfigError) as error:
        load_settings()

    assert str(error.value) == EXPECTED_ERROR


@pytest.mark.parametrize("value", ["", "   ", "\n"])
def test_em_producao_variavel_em_branco_e_citada_pelo_nome(
    env: pytest.MonkeyPatch, value: str
) -> None:
    env.setenv(KEY, value)

    with pytest.raises(ConfigError) as error:
        load_settings()

    assert str(error.value) == EXPECTED_ERROR


def test_em_producao_a_chave_fica_disponivel(env: pytest.MonkeyPatch) -> None:
    env.setenv(KEY, FAKE_TURNSTILE_KEY)

    secret = load_settings().captcha_secret()

    assert secret is not None
    assert secret.get_secret_value() == FAKE_TURNSTILE_KEY


@pytest.mark.parametrize("environment", ["development", "test", " Development "])
def test_em_ambiente_local_sem_a_chave_o_captcha_fica_desligado(
    env: pytest.MonkeyPatch, environment: str
) -> None:
    env.setenv("ENVIRONMENT", environment)

    assert load_settings().captcha_secret() is None


@pytest.mark.parametrize("value", ["", "   "])
def test_em_ambiente_local_chave_em_branco_desliga_o_captcha(
    env: pytest.MonkeyPatch, value: str
) -> None:
    env.setenv("ENVIRONMENT", "development")
    env.setenv(KEY, value)

    assert load_settings().captcha_secret() is None


@pytest.mark.parametrize("environment", ["development", "test"])
def test_em_ambiente_local_com_a_chave_o_captcha_liga(
    env: pytest.MonkeyPatch, environment: str
) -> None:
    env.setenv("ENVIRONMENT", environment)
    env.setenv(KEY, FAKE_TURNSTILE_KEY)

    secret = load_settings().captcha_secret()

    assert secret is not None
    assert secret.get_secret_value() == FAKE_TURNSTILE_KEY


def test_espaco_e_quebra_de_linha_colados_saem_da_chave(env: pytest.MonkeyPatch) -> None:
    env.setenv(KEY, f" {FAKE_TURNSTILE_KEY}\n")

    secret = load_settings().captcha_secret()

    assert secret is not None
    assert secret.get_secret_value() == FAKE_TURNSTILE_KEY


def test_a_chave_nao_aparece_no_repr_nem_no_str(env: pytest.MonkeyPatch) -> None:
    env.setenv(KEY, FAKE_TURNSTILE_KEY)

    settings = load_settings()

    for text in (repr(settings), str(settings)):
        assert FAKE_TURNSTILE_KEY not in text


def test_falta_do_captcha_e_da_contagem_cita_todas_as_variaveis(
    env: pytest.MonkeyPatch,
) -> None:
    env.delenv("USAGE_HMAC_SECRET")

    with pytest.raises(ConfigError) as error:
        load_settings()

    assert str(error.value) == f"Configuração inválida: {KEY}, USAGE_HMAC_SECRET"
