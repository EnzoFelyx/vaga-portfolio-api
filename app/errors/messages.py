"""Códigos fixos e mensagens de erro em pt-BR, usados por todos os handlers.

O site traduz pelo `code`; a `message` é só um texto padrão em português.
"""

from enum import StrEnum

from app.limits import MAX_JOB_TEXT_LENGTH, MIN_JOB_TEXT_LENGTH, VISITOR_DAILY_LIMIT

# Limite com ponto de milhar, no padrão pt-BR (10.000).
_LIMIT_LABEL = f"{MAX_JOB_TEXT_LENGTH:,}".replace(",", ".")


class ErrorCode(StrEnum):
    """Códigos estáveis dos erros da API. Não renomear: o site depende deles."""

    NOT_FOUND = "not_found"
    METHOD_NOT_ALLOWED = "method_not_allowed"
    INVALID_REQUEST = "invalid_request"
    TEXT_TOO_LONG = "text_too_long"
    TEXT_TOO_SHORT = "text_too_short"
    REQUEST_FAILED = "request_failed"
    INTERNAL_ERROR = "internal_error"
    MODEL_TIMEOUT = "model_timeout"
    MODEL_INVALID_RESPONSE = "model_invalid_response"
    MODEL_UNAVAILABLE = "model_unavailable"
    REGION_NOT_AVAILABLE = "region_not_available"
    RATE_LIMITED = "rate_limited"
    DAILY_LIMIT_REACHED = "daily_limit_reached"
    BODY_TOO_LARGE = "body_too_large"
    CAPTCHA_FAILED = "captcha_failed"


ERROR_MESSAGES: dict[ErrorCode, str] = {
    ErrorCode.NOT_FOUND: "Endereço não encontrado.",
    ErrorCode.METHOD_NOT_ALLOWED: "Método não permitido para este endereço.",
    ErrorCode.INVALID_REQUEST: "Os dados enviados são inválidos.",
    ErrorCode.TEXT_TOO_LONG: (
        f"O texto da vaga passa do limite de {_LIMIT_LABEL} caracteres. Envie um texto menor."
    ),
    ErrorCode.TEXT_TOO_SHORT: (
        f"O texto da vaga precisa ter pelo menos {MIN_JOB_TEXT_LENGTH} caracteres."
    ),
    ErrorCode.REQUEST_FAILED: "Não foi possível atender o pedido.",
    ErrorCode.INTERNAL_ERROR: "Algo deu errado do nosso lado. Tente de novo em instantes.",
    ErrorCode.MODEL_TIMEOUT: "A análise demorou demais. Tente de novo em instantes.",
    ErrorCode.MODEL_INVALID_RESPONSE: (
        "Não consegui montar uma resposta confiável para esta vaga. Tente de novo."
    ),
    ErrorCode.MODEL_UNAVAILABLE: (
        "O serviço de análise está indisponível no momento. Tente de novo mais tarde."
    ),
    ErrorCode.REGION_NOT_AVAILABLE: (
        "Esta análise ainda não está disponível no seu país. "
        "O resto do portfólio funciona normalmente."
    ),
    ErrorCode.RATE_LIMITED: (
        f"Você chegou ao limite de {VISITOR_DAILY_LIMIT} análises por hoje. Tente de novo amanhã."
    ),
    ErrorCode.DAILY_LIMIT_REACHED: "As análises de hoje acabaram. Tente de novo amanhã.",
    ErrorCode.BODY_TOO_LARGE: "O pedido é grande demais. Envie um texto menor.",
    ErrorCode.CAPTCHA_FAILED: (
        "Não consegui confirmar que você é uma pessoa. Recarregue a página e tente de novo."
    ),
}
