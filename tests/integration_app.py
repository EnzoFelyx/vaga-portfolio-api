"""API para os testes de integração com o uvicorn de verdade.

Catálogo real, IA falsa e contagem no Redis falso (o endereço vem do ambiente do processo).
Nunca lê o `.env`.
"""

import os

from fastapi import FastAPI
from pydantic import SecretStr

from app.analysis.model_client import ModelClient, ModelOutput, ModelRequest, get_model_client
from app.captcha.verifier import (
    CaptchaVerifier,
    TurnstileVerifier,
    expected_hostname,
    get_captcha_verifier,
)
from app.config import Settings
from app.errors.exceptions import ModelUnavailableError
from app.main import create_app
from tests.fake_model import FakeModelClient
from tests.fake_model_app import RAW_RESPONSE
from tests.settings import ALLOWED_ORIGIN, FAKE_API_KEY, FAKE_TURNSTILE_KEY

# Vaga com este marcador faz a IA falsa falhar (a falha do Gemini conta no limite).
MODEL_FAILURE_MARKER = "FALHA-DO-MODELO"
REDIS_URL_VAR = "TEST_REDIS_URL"
REDIS_TOKEN_VAR = "TEST_REDIS_TOKEN"  # noqa: S105
TURNSTILE_URL_VAR = "TEST_TURNSTILE_URL"
HMAC_SECRET_VAR = "TEST_HMAC_SECRET"  # noqa: S105


class _MarkerModel:
    """IA falsa: responde sempre igual, e falha se a vaga tiver o marcador."""

    def __init__(self) -> None:
        self._ok = FakeModelClient(RAW_RESPONSE)

    async def analyze(self, request: ModelRequest) -> ModelOutput:
        if MODEL_FAILURE_MARKER in request.job_message:
            raise ModelUnavailableError("falha de teste")
        return await self._ok.analyze(request)


def create_integration_app() -> FastAPI:
    """API com a contagem no Redis falso e o captcha ligado, na Cloudflare falsa."""
    settings = Settings(
        _env_file=None,
        allowed_origin=ALLOWED_ORIGIN,
        gemini_api_key=SecretStr(FAKE_API_KEY),
        environment="development",
        allow_any_country=True,
        upstash_redis_rest_url=os.environ[REDIS_URL_VAR],
        upstash_redis_rest_token=SecretStr(os.environ[REDIS_TOKEN_VAR]),
        usage_hmac_secret=SecretStr(os.environ[HMAC_SECRET_VAR]),
        turnstile_secret_key=SecretStr(FAKE_TURNSTILE_KEY),
    )
    app = create_app(settings)
    client: ModelClient = _MarkerModel()
    app.dependency_overrides[get_model_client] = lambda: client
    # A Cloudflare falsa local no lugar da de verdade: o endereço só se troca pelo construtor.
    verifier: CaptchaVerifier = TurnstileVerifier(
        SecretStr(FAKE_TURNSTILE_KEY),
        expected_hostname(ALLOWED_ORIGIN),
        url=f"{os.environ[TURNSTILE_URL_VAR]}/turnstile/v0/siteverify",
    )
    app.dependency_overrides[get_captcha_verifier] = lambda: verifier
    return app
