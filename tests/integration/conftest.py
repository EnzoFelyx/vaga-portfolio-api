"""Serviço de integração: uvicorn de verdade, IA falsa e Redis falso por HTTP. Sem gastar cota."""

import ipaddress
import itertools
from collections.abc import Iterator
from dataclasses import dataclass
from pathlib import Path

import httpx2
import pytest

from tests.fake_redis import FakeRedis, run_fake_redis
from tests.integration_app import HMAC_SECRET_VAR, REDIS_TOKEN_VAR, REDIS_URL_VAR
from tests.settings import ALLOWED_ORIGIN, FAKE_HMAC_SECRET, FAKE_REDIS_TOKEN
from tests.uvicorn_server import run_uvicorn

FACTORY = "tests.integration_app:create_integration_app"
REQUEST_TIMEOUT_SECONDS = 10.0
IP_HEADER = "x-vercel-forwarded-for"
_FIRST_IP = int(ipaddress.IPv4Address("203.0.113.1"))
_NEW_IPS = (str(ipaddress.IPv4Address(_FIRST_IP + n)) for n in itertools.count())


@dataclass(frozen=True)
class Service:
    base_url: str
    redis: FakeRedis
    log_path: Path

    def new_ip(self) -> str:
        """Um IP de visitante que nenhum outro teste usou."""
        return next(_NEW_IPS)

    def post_analysis(self, text: str, *, ip: str, language: str = "pt") -> httpx2.Response:
        return httpx2.post(
            f"{self.base_url}/analyses",
            json={"text": text, "language": language},
            headers={IP_HEADER: ip, "Origin": ALLOWED_ORIGIN},
            timeout=REQUEST_TIMEOUT_SECONDS,
        )

    def log(self) -> str:
        return self.log_path.read_text(encoding="utf-8")


@pytest.fixture(scope="session")
def _running_service(tmp_path_factory: pytest.TempPathFactory) -> Iterator[Service]:
    """Um uvicorn só para todos os testes: a API não guarda estado, a contagem fica no Redis."""
    log_path = tmp_path_factory.mktemp("integration") / "uvicorn.log"
    with run_fake_redis(FAKE_REDIS_TOKEN) as (redis, redis_url):
        env = {
            REDIS_URL_VAR: redis_url,
            REDIS_TOKEN_VAR: FAKE_REDIS_TOKEN,
            HMAC_SECRET_VAR: FAKE_HMAC_SECRET,
        }
        with run_uvicorn(FACTORY, log_path, env) as base_url:
            yield Service(base_url=base_url, redis=redis, log_path=log_path)


@pytest.fixture
def service(_running_service: Service) -> Service:
    """O serviço com o Redis falso vazio: a contagem começa do zero em cada teste."""
    _running_service.redis.reset()
    return _running_service
