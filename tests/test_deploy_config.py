"""Configuração da Vercel: o ponto de entrada liga a API e o `vercel.json` aponta para ele."""

import importlib
import json
import sys
import tomllib
from pathlib import Path

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.analysis.gemini_client import MODEL_TIMEOUT_SECONDS
from app.captcha.verifier import VERIFY_TIMEOUT_SECONDS
from app.config import ConfigError
from app.usage.store import STORE_TIMEOUT_SECONDS
from tests.settings import ALLOWED_ORIGIN, FAKE_API_KEY, FAKE_TURNSTILE_KEY

ROOT = Path(__file__).resolve().parent.parent
ENTRYPOINT_MODULE = "app.asgi"
ENTRYPOINT_FILE = "app/asgi.py"
# A análise conta o visitante e o total do dia.
STORE_CALLS_PER_ANALYSIS = 2

PRODUCTION_ENV = {
    "ALLOWED_ORIGIN": ALLOWED_ORIGIN,
    "GEMINI_API_KEY": FAKE_API_KEY,
    "UPSTASH_REDIS_REST_URL": "https://redis.invalid",
    "UPSTASH_REDIS_REST_TOKEN": "token-de-mentira",
    "USAGE_HMAC_SECRET": "segredo-de-mentira",
    "TURNSTILE_SECRET_KEY": FAKE_TURNSTILE_KEY,
}


@pytest.fixture
def production_env(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> pytest.MonkeyPatch:
    """Ambiente como o da Vercel: só as variáveis de produção, sem o `.env` do computador."""
    monkeypatch.chdir(tmp_path)
    for name in ("ENVIRONMENT", "ALLOW_ANY_COUNTRY", "GEMINI_MODEL"):
        monkeypatch.delenv(name, raising=False)
    for name, value in PRODUCTION_ENV.items():
        monkeypatch.setenv(name, value)
    monkeypatch.delitem(sys.modules, ENTRYPOINT_MODULE, raising=False)
    return monkeypatch


def test_entrypoint_starts_in_production(production_env: pytest.MonkeyPatch) -> None:
    app = importlib.import_module(ENTRYPOINT_MODULE).app
    assert isinstance(app, FastAPI)
    with TestClient(app) as client:
        assert client.get("/health").json() == {"status": "ok"}
        # Sem o cabeçalho de país da Vercel, produção bloqueia: não há como liberar por engano.
        availability = client.get("/analyses/availability").json()
    assert availability == {"available": False, "reason": "region"}


@pytest.mark.parametrize("name", sorted(PRODUCTION_ENV))
def test_entrypoint_refuses_to_start_without_variable(
    production_env: pytest.MonkeyPatch, name: str
) -> None:
    production_env.delenv(name)
    with pytest.raises(ConfigError, match=name):
        importlib.import_module(ENTRYPOINT_MODULE)


def test_vercel_files_point_to_the_entrypoint() -> None:
    pyproject = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))
    assert pyproject["tool"]["vercel"]["entrypoint"] == f"{ENTRYPOINT_MODULE}:app"
    assert (ROOT / ENTRYPOINT_FILE).is_file()
    config = json.loads((ROOT / "vercel.json").read_text(encoding="utf-8"))
    assert list(config["functions"]) == [ENTRYPOINT_FILE]


def test_function_outlives_the_slowest_analysis() -> None:
    config = json.loads((ROOT / "vercel.json").read_text(encoding="utf-8"))
    slowest = (
        MODEL_TIMEOUT_SECONDS
        + VERIFY_TIMEOUT_SECONDS
        + STORE_CALLS_PER_ANALYSIS * STORE_TIMEOUT_SECONDS
    )
    # Se a Vercel cortasse antes, a pessoa receberia o erro dela no lugar do `model_timeout`.
    assert config["functions"][ENTRYPOINT_FILE]["maxDuration"] > slowest
