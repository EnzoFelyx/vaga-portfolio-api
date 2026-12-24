"""Handlers que devolvem todo erro no formato único (`code` e `message`)."""

from collections.abc import Mapping
from http import HTTPStatus

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.errors.messages import ERROR_MESSAGES, ErrorCode
from app.errors.schemas import ErrorResponse

_HTTP_STATUS_CODES: dict[int, ErrorCode] = {
    HTTPStatus.NOT_FOUND: ErrorCode.NOT_FOUND,
    HTTPStatus.METHOD_NOT_ALLOWED: ErrorCode.METHOD_NOT_ALLOWED,
}


def error_response(
    status_code: int, code: ErrorCode, headers: Mapping[str, str] | None = None
) -> JSONResponse:
    """Monta a resposta de erro com a mensagem fixa do `code`."""
    body = ErrorResponse(code=code, message=ERROR_MESSAGES[code])
    return JSONResponse(body.model_dump(mode="json"), status_code=status_code, headers=headers)


async def _http_error(_request: Request, exc: Exception) -> JSONResponse:
    # Só a rota inexistente e o método não permitido têm código próprio; o texto
    # de `exc.detail` nunca sai, porque pode trazer detalhe interno.
    if not isinstance(exc, StarletteHTTPException):
        raise exc
    code = _HTTP_STATUS_CODES.get(exc.status_code, ErrorCode.REQUEST_FAILED)
    return error_response(exc.status_code, code, headers=exc.headers)


async def _validation_error(_request: Request, _exc: Exception) -> JSONResponse:
    # Descarta `input`, `ctx` e `loc`: o texto enviado pode ter dado pessoal.
    return error_response(HTTPStatus.UNPROCESSABLE_CONTENT, ErrorCode.INVALID_REQUEST)


def register_error_handlers(app: FastAPI) -> None:
    """Registra 404/405/422. A falha inesperada (500) fica no `UnexpectedErrorMiddleware`."""
    app.add_exception_handler(StarletteHTTPException, _http_error)
    app.add_exception_handler(RequestValidationError, _validation_error)
