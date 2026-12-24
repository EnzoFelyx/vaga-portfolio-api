"""Conferência do captcha (Cloudflare Turnstile) antes da contagem e da IA.

Cloudflare fora do ar não derruba a análise: o aviso no log leva só o tipo do problema, e os
limites por dia seguem valendo. Chave nossa recusada não libera: seria deixar a porta aberta sem
ninguém saber. Nenhuma mensagem de erro nem log leva a chave, o código do visitante ou a resposta.
"""

import asyncio
import logging
from http import HTTPStatus
from typing import Annotated, Protocol
from urllib.parse import urlsplit

import httpx2
from fastapi import Depends, Request
from pydantic import SecretStr

from app.errors.exceptions import CaptchaFailedError, ModelUnavailableError

logger = logging.getLogger(__name__)

# Endereço da conferência. Constante; só o construtor troca (os testes apontam para uma
# Cloudflare falsa local).
SITEVERIFY_URL = "https://challenges.cloudflare.com/turnstile/v0/siteverify"
# Limite da chamada, no total (conexão, envio e resposta).
VERIFY_TIMEOUT_SECONDS = 2.0
_OUR_KEY_ERRORS = frozenset({"missing-input-secret", "invalid-input-secret"})
_CLOUDFLARE_INTERNAL_ERROR = "internal-error"


class CaptchaVerifier(Protocol):
    async def verify(self, token: SecretStr | None) -> None:
        """Passa se o código é válido; senão levanta `CaptchaFailedError` (403) ou, com a nossa
        chave recusada, `ModelUnavailableError` (503). Cloudflare fora do ar também passa."""
        ...

    async def aclose(self) -> None: ...


def _error_codes(payload: object) -> list[str]:
    if not isinstance(payload, dict):
        return []
    codes = payload.get("error-codes")
    return [code for code in codes if isinstance(code, str)] if isinstance(codes, list) else []


class TurnstileVerifier:
    def __init__(
        self,
        secret: SecretStr,
        expected_hostname: str,
        *,
        url: str = SITEVERIFY_URL,
        client: httpx2.AsyncClient | None = None,
    ) -> None:
        self._secret = secret
        self._hostname = expected_hostname
        self._url = url
        self._client = (
            client if client is not None else httpx2.AsyncClient(timeout=VERIFY_TIMEOUT_SECONDS)
        )

    async def _post(self, token: str) -> tuple[int, object] | str:
        """A resposta (status e corpo) ou, se a chamada falhou, o tipo do problema."""
        # Só `secret` e `response`: sem `remoteip`, o IP da pessoa não vai para a Cloudflare.
        body = {"secret": self._secret.get_secret_value(), "response": token}
        try:
            async with asyncio.timeout(VERIFY_TIMEOUT_SECONDS):
                response = await self._client.post(self._url, json=body)
        except TimeoutError:
            return "timeout"
        except httpx2.HTTPError, httpx2.InvalidURL:
            return "network"
        try:
            payload: object = response.json()
        except ValueError:
            payload = None
        return response.status_code, payload

    async def verify(self, token: SecretStr | None) -> None:
        code = "" if token is None else token.get_secret_value().strip()
        # O código da Cloudflare é ASCII; outro texto pode nem virar UTF-8 e quebraria o envio.
        if not code or not code.isascii():
            raise CaptchaFailedError("Código ausente ou malformado")
        reply = await self._post(code)
        problem = self._decide(reply)
        if problem is not None:
            # Fora de qualquer `except`: o log leva só o tipo, e nada encadeia o pedido.
            logger.warning("Captcha indisponível, análise segue: %s", problem)

    def _decide(self, reply: tuple[int, object] | str) -> str | None:
        """Levanta o erro da recusa; devolve o tipo do problema se a Cloudflare falhou (a análise
        segue) ou `None` se o código foi aceito."""
        if isinstance(reply, str):
            return reply
        status, payload = reply
        errors = _error_codes(payload)
        if _OUR_KEY_ERRORS.intersection(errors):
            # A chave é nossa (configuração). Qualquer status HTTP vale.
            logger.error("Captcha: a Cloudflare recusou a chave secreta da API")
            raise ModelUnavailableError("Chave do captcha recusada")
        # Só estes status são falha da Cloudflare. Um 4xx pode ser a recusa do código, que quem
        # envia controla: tratá-lo como queda deixaria passar um código inventado.
        if status >= HTTPStatus.INTERNAL_SERVER_ERROR or status == HTTPStatus.TOO_MANY_REQUESTS:
            return f"http_{status}"
        if not isinstance(payload, dict):
            return "invalid_format"
        success = payload.get("success")
        if not isinstance(success, bool):
            return "invalid_format"
        if not success:
            if _CLOUDFLARE_INTERNAL_ERROR in errors:
                return "internal_error"
            raise CaptchaFailedError("Código recusado")
        hostname = payload.get("hostname")
        if not isinstance(hostname, str):
            return "invalid_format"
        if hostname.lower() != self._hostname:
            raise CaptchaFailedError("Código de outro site")
        return None

    async def aclose(self) -> None:
        await self._client.aclose()


def expected_hostname(allowed_origin: str) -> str:
    """O host do site, que a Cloudflare devolve no `hostname` de um código válido."""
    return (urlsplit(allowed_origin).hostname or "").lower()


def get_captcha_verifier(request: Request) -> CaptchaVerifier | None:
    """Dependência: o verificador criado ao ligar, ou `None` se o captcha está desligado."""
    # Sem `getattr` com padrão: o `create_app` sempre define o atributo, e a falta dele é bug.
    verifier: CaptchaVerifier | None = request.app.state.captcha_verifier
    return verifier


CaptchaVerifierDep = Annotated[CaptchaVerifier | None, Depends(get_captcha_verifier)]
