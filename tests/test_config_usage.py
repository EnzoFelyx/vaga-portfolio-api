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

URL = "UPSTASH_REDIS_REST_URL"
TOKEN = "UPSTASH_REDIS_REST_TOKEN"  # noqa: S105
SECRET = "USAGE_HMAC_SECRET"  # noqa: S105
VALUES = {URL: FAKE_REDIS_URL, TOKEN: FAKE_REDIS_TOKEN, SECRET: FAKE_HMAC_SECRET}


@pytest.fixture
def env(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> pytest.MonkeyPatch:
    """Ambiente sem .env e sem as variáveis da contagem; só origem e chave do Gemini."""
    monkeypatch.chdir(tmp_path)
    for name in ("GEMINI_MODEL", "ENVIRONMENT", "ALLOW_ANY_COUNTRY", URL, TOKEN, SECRET):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setenv("ALLOWED_ORIGIN", "https://site.example")
    monkeypatch.setenv("GEMINI_API_KEY", FAKE_API_KEY)
    monkeypatch.setenv("TURNSTILE_SECRET_KEY", FAKE_TURNSTILE_KEY)
    return monkeypatch


def _set(env: pytest.MonkeyPatch, *names: str) -> None:
    for name in names:
        env.setenv(name, VALUES[name])


@pytest.mark.parametrize("environment", [None, "production", "staging", "prod", "devel", ""])
def test_fora_de_ambiente_local_as_tres_variaveis_sao_obrigatorias(
    env: pytest.MonkeyPatch, environment: str | None
) -> None:
    if environment is not None:
        env.setenv("ENVIRONMENT", environment)

    with pytest.raises(ConfigError) as error:
        load_settings()

    assert str(error.value) == f"Configuração inválida: {TOKEN}, {URL}, {SECRET}"


@pytest.mark.parametrize("missing", [URL, TOKEN, SECRET])
def test_em_producao_cada_variavel_ausente_e_citada_pelo_nome(
    env: pytest.MonkeyPatch, missing: str
) -> None:
    _set(env, *(name for name in VALUES if name != missing))

    with pytest.raises(ConfigError) as error:
        load_settings()

    assert str(error.value) == f"Configuração inválida: {missing}"


@pytest.mark.parametrize("blank", [URL, TOKEN, SECRET])
@pytest.mark.parametrize("value", ["", "   "])
def test_em_producao_variavel_em_branco_e_citada_pelo_nome(
    env: pytest.MonkeyPatch, blank: str, value: str
) -> None:
    _set(env, *VALUES)
    env.setenv(blank, value)

    with pytest.raises(ConfigError) as error:
        load_settings()

    assert str(error.value) == f"Configuração inválida: {blank}"


def test_erro_com_origem_invalida_cita_o_nome_e_nunca_mostra_valores(
    env: pytest.MonkeyPatch,
) -> None:
    env.setenv("ALLOWED_ORIGIN", "valor-invalido-secreto")
    env.setenv(TOKEN, FAKE_REDIS_TOKEN)

    with pytest.raises(ConfigError) as error:
        load_settings()

    assert "ALLOWED_ORIGIN" in str(error.value)
    for value in ("valor-invalido-secreto", FAKE_REDIS_TOKEN):
        assert value not in str(error.value)


@pytest.mark.parametrize("environment", ["development", "test", " Development "])
def test_em_ambiente_local_sem_as_tres_a_contagem_fica_desligada(
    env: pytest.MonkeyPatch, environment: str
) -> None:
    env.setenv("ENVIRONMENT", environment)

    settings = load_settings()

    assert settings.usage_credentials() is None


@pytest.mark.parametrize(
    "present",
    [(URL,), (TOKEN,), (SECRET,), (URL, TOKEN), (URL, SECRET), (TOKEN, SECRET)],
)
def test_em_ambiente_local_so_parte_das_variaveis_cita_as_que_faltam(
    env: pytest.MonkeyPatch, present: tuple[str, ...]
) -> None:
    env.setenv("ENVIRONMENT", "development")
    _set(env, *present)

    with pytest.raises(ConfigError) as error:
        load_settings()

    expected = ", ".join(sorted(name for name in VALUES if name not in present))
    assert str(error.value) == f"Configuração inválida: {expected}"


def test_em_ambiente_local_variavel_em_branco_conta_como_faltando(
    env: pytest.MonkeyPatch,
) -> None:
    env.setenv("ENVIRONMENT", "test")
    _set(env, *VALUES)
    env.setenv(TOKEN, "  ")

    with pytest.raises(ConfigError) as error:
        load_settings()

    assert str(error.value) == f"Configuração inválida: {TOKEN}"


@pytest.mark.parametrize("environment", [None, "development", "test"])
def test_com_as_tres_variaveis_as_credenciais_ficam_disponiveis(
    env: pytest.MonkeyPatch, environment: str | None
) -> None:
    if environment is not None:
        env.setenv("ENVIRONMENT", environment)
    _set(env, *VALUES)

    settings = load_settings()
    credentials = settings.usage_credentials()

    assert credentials is not None
    url, token, secret = credentials
    assert url == FAKE_REDIS_URL
    assert token.get_secret_value() == FAKE_REDIS_TOKEN
    assert secret.get_secret_value() == FAKE_HMAC_SECRET


def test_credenciais_nao_aparecem_no_repr_nem_no_str(env: pytest.MonkeyPatch) -> None:
    _set(env, *VALUES)

    settings = load_settings()

    for text in (repr(settings), str(settings)):
        assert FAKE_REDIS_TOKEN not in text
        assert FAKE_HMAC_SECRET not in text


@pytest.mark.parametrize(
    "url",
    [
        "http://redis.example",
        "https://",
        "redis.example",
        "rediss://redis.example:6379",
        "https://redis.example?x=1",
    ],
)
def test_endereco_errado_em_producao_nao_liga_e_cita_so_o_nome(
    env: pytest.MonkeyPatch, url: str
) -> None:
    _set(env, *VALUES)
    env.setenv(URL, url)

    with pytest.raises(ConfigError) as error:
        load_settings()

    assert URL in str(error.value)
    assert url not in str(error.value)


def test_redis_local_sem_https_e_aceito(env: pytest.MonkeyPatch) -> None:
    env.setenv("ENVIRONMENT", "development")
    _set(env, *VALUES)
    env.setenv(URL, "http://127.0.0.1:9")

    assert load_settings().usage_credentials() is not None


def test_espaco_e_quebra_de_linha_colados_saem_do_endereco_e_do_token(
    env: pytest.MonkeyPatch,
) -> None:
    _set(env, *VALUES)
    env.setenv(URL, f" {FAKE_REDIS_URL}\n")
    env.setenv(TOKEN, f"{FAKE_REDIS_TOKEN}\n")

    credentials = load_settings().usage_credentials()

    assert credentials is not None
    assert credentials[0] == FAKE_REDIS_URL
    assert credentials[1].get_secret_value() == FAKE_REDIS_TOKEN
