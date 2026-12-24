"""Middleware ASGI que recusa corpo acima de `MAX_BODY_BYTES` com 413 `body_too_large`.

Recusa pelo `Content-Length` e também conta os bytes que chegam, para o cabeçalho ausente
(corpo em pedaços) ou mentiroso. Lê até o limite e repassa o corpo à rota. Não levanta exceção
no `receive`, porque o FastAPI a transformaria em 400.
"""

import asyncio
from contextlib import suppress
from http import HTTPStatus

from starlette.datastructures import Headers
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from app.errors.handlers import error_response
from app.errors.messages import ErrorCode
from app.limits import MAX_BODY_BYTES

# Tempo máximo para descartar o resto de um corpo recusado.
DRAIN_TIMEOUT_SECONDS = 1.0


class BodySizeLimitMiddleware:
    def __init__(self, app: ASGIApp, max_bytes: int = MAX_BODY_BYTES) -> None:
        self.app = app
        self._max_bytes = max_bytes

    async def _drain(self, receive: Receive) -> None:
        """Descarta o resto do corpo, até mais `max_bytes` e com tempo limite.

        Se o servidor fechar a conexão com bytes por ler, o sistema a derruba, e quem enviou
        pode ver uma queda em vez do 413.
        """
        remaining = self._max_bytes
        with suppress(TimeoutError):
            async with asyncio.timeout(DRAIN_TIMEOUT_SECONDS):
                while remaining > 0:
                    message = await receive()
                    if not message.get("more_body", False):
                        return
                    remaining -= len(message.get("body", b""))

    async def _reject(
        self, scope: Scope, receive: Receive, send: Send, *, more_body: bool = True
    ) -> None:
        if more_body:
            await self._drain(receive)
        response = error_response(HTTPStatus.CONTENT_TOO_LARGE, ErrorCode.BODY_TOO_LARGE)
        await response(scope, receive, send)

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        declared = Headers(scope=scope).get("content-length")
        if declared is not None and declared.isdecimal() and int(declared) > self._max_bytes:
            await self._reject(scope, receive, send)
            return

        buffered: list[Message] = []
        total = 0
        while True:
            message = await receive()
            buffered.append(message)
            if message["type"] != "http.request":
                break
            total += len(message.get("body", b""))
            more_body = message.get("more_body", False)
            if total > self._max_bytes:
                await self._reject(scope, receive, send, more_body=more_body)
                return
            if not more_body:
                break

        pending = iter(buffered)

        async def replay() -> Message:
            # Primeiro o que já foi lido; depois o `receive` de verdade (desconexão).
            return next(pending, None) or await receive()

        await self.app(scope, replay, send)
