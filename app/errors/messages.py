"""Códigos fixos e mensagens de erro em pt-BR, usados por todos os handlers.

O site traduz pelo `code`; a `message` é só um texto padrão em português.
"""

from enum import StrEnum


class ErrorCode(StrEnum):
    """Códigos estáveis dos erros da API. Não renomear: o site depende deles."""

    NOT_FOUND = "not_found"
    METHOD_NOT_ALLOWED = "method_not_allowed"
    INVALID_REQUEST = "invalid_request"
    REQUEST_FAILED = "request_failed"
    INTERNAL_ERROR = "internal_error"


ERROR_MESSAGES: dict[ErrorCode, str] = {
    ErrorCode.NOT_FOUND: "Endereço não encontrado.",
    ErrorCode.METHOD_NOT_ALLOWED: "Método não permitido para este endereço.",
    ErrorCode.INVALID_REQUEST: "Os dados enviados são inválidos.",
    ErrorCode.REQUEST_FAILED: "Não foi possível atender o pedido.",
    ErrorCode.INTERNAL_ERROR: "Algo deu errado do nosso lado. Tente de novo em instantes.",
}
