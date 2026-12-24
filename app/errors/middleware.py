"""Middleware ASGI que captura a falha inesperada e responde o 500 no formato único.

Não é um handler de `Exception` porque o Starlette relança a exceção depois dele, e o
servidor grava o traceback inteiro (com a mensagem do erro, que pode ter o texto da vaga).
Fica dentro do `CORSMiddleware`, que cuida dos cabeçalhos CORS e do `Vary` do 500.
"""

import logging
from http import HTTPStatus

from starlette.types import ASGIApp, Message, Receive, Scope, Send

from app.errors.handlers import error_response
from app.errors.messages import ErrorCode

logger = logging.getLogger(__name__)


class UnexpectedErrorMiddleware:
    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        response_started = False

        async def tracking_send(message: Message) -> None:
            nonlocal response_started
            if message["type"] == "http.response.start":
                response_started = True
            await send(message)

        try:
            await self.app(scope, receive, tracking_send)
        except Exception as exc:
            # Registra só o tipo, o método e o caminho (sem query): a mensagem do erro
            # e o corpo do pedido podem ter dado pessoal.
            logger.error(
                "Falha inesperada: %s em %s %s", type(exc).__name__, scope["method"], scope["path"]
            )
            if response_started:
                # Não dá mais para trocar a resposta; derruba a conexão com um erro novo,
                # sem a mensagem original.
                raise RuntimeError("Falha inesperada depois de iniciar a resposta") from None
            response = error_response(HTTPStatus.INTERNAL_SERVER_ERROR, ErrorCode.INTERNAL_ERROR)
            await response(scope, receive, send)
