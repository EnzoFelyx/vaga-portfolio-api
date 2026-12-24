"""Serviço de integração: uvicorn de verdade, IA falsa e Redis falso por HTTP. Sem gastar cota."""

import ipaddress
import itertools
from collections.abc import Iterator
from dataclasses import dataclass
from pathlib import Path

import httpx2
import pytest

from tests.fake_redis import FakeRedis, run_fake_redis
from tests.fake_turnstile import FakeTurnstile, run_fake_turnstile
from tests.integration_app import (
    HMAC_SECRET_VAR,
    REDIS_TOKEN_VAR,
    REDIS_URL_VAR,
    TURNSTILE_URL_VAR,
)
from tests.settings import ALLOWED_ORIGIN, FAKE_HMAC_SECRET, FAKE_REDIS_TOKEN, FAKE_TURNSTILE_KEY
from tests.uvicorn_server import run_uvicorn

FACTORY = "tests.integration_app:create_integration_app"
REQUEST_TIMEOUT_SECONDS = 10.0
IP_HEADER = "x-vercel-forwarded-for"
_FIRST_IP = int(ipaddress.IPv4Address("203.0.113.1"))
_NEW_IPS = (str(ipaddress.IPv4Address(_FIRST_IP + n)) for n in itertools.count())
_NEW_TOKENS = itertools.count()


@dataclass(frozen=True)
class Service:
    base_url: str
    redis: FakeRedis
    turnstile: FakeTurnstile
    log_path: Path

    def new_ip(self) -> str:
        """Um IP de visitante que nenhum outro teste usou."""
        return next(_NEW_IPS)

    def new_token(self) -> str:
        """Um código de captcha válido que nenhum outro teste usou (cada um vale uma vez)."""
        return f"codigo-valido-{next(_NEW_TOKENS)}"

    def post_analysis(self, text: str, *, ip: str, language: str = "pt") -> httpx2.Response:
        """Envia a análise com um código de captcha válido e novo."""
        return self.post_with_captcha(
            text, ip=ip, captcha_token=self.new_token(), language=language
        )

    def post_with_captcha(
        self, text: str, *, ip: str, captcha_token: str | None, language: str = "pt"
    ) -> httpx2.Response:
        """Envia a análise com o código dado; `None` não manda o campo."""
        body: dict[str, str] = {"text": text, "language": language}
        if captcha_token is not None:
            body["captcha_token"] = captcha_token
        return httpx2.post(
            f"{self.base_url}/analyses",
            json=body,
            headers={IP_HEADER: ip, "Origin": ALLOWED_ORIGIN},
            timeout=REQUEST_TIMEOUT_SECONDS,
        )

    def log(self) -> str:
        return self.log_path.read_text(encoding="utf-8")


@pytest.fixture(scope="session")
def _running_service(tmp_path_factory: pytest.TempPathFactory) -> Iterator[Service]:
    """Um uvicorn só para todos os testes: a API não guarda estado, a contagem fica no Redis."""
    log_path = tmp_path_factory.mktemp("integration") / "uvicorn.log"
    with (
        run_fake_redis(FAKE_REDIS_TOKEN) as (redis, redis_url),
        run_fake_turnstile(FAKE_TURNSTILE_KEY) as (turnstile, turnstile_url),
    ):
        env = {
            REDIS_URL_VAR: redis_url,
            REDIS_TOKEN_VAR: FAKE_REDIS_TOKEN,
            HMAC_SECRET_VAR: FAKE_HMAC_SECRET,
            TURNSTILE_URL_VAR: turnstile_url,
        }
        with run_uvicorn(FACTORY, log_path, env) as base_url:
            yield Service(base_url=base_url, redis=redis, turnstile=turnstile, log_path=log_path)


@pytest.fixture
def service(_running_service: Service) -> Service:
    """O serviço com o Redis e a Cloudflare falsos vazios: cada teste começa do zero."""
    _running_service.redis.reset()
    _running_service.turnstile.reset()
    return _running_service
