"""Exceções de domínio que viram resposta de erro no formato único.

As mensagens destas exceções são fixas: nunca carregam o texto da vaga, a resposta do modelo,
a chave nem o corpo do erro do provedor.
"""

from http import HTTPStatus

from app.errors.messages import ErrorCode


class ApiError(Exception):
    """Erro esperado com status HTTP e `code` próprios. O handler lê só esses dois campos."""

    status_code: int
    code: ErrorCode


class ModelTimeoutError(ApiError):
    """A chamada ao modelo passou do tempo limite."""

    status_code = HTTPStatus.GATEWAY_TIMEOUT
    code = ErrorCode.MODEL_TIMEOUT


class InvalidModelResponseError(ApiError, ValueError):
    """O modelo recusou, cortou a resposta ou devolveu algo fora do schema."""

    status_code = HTTPStatus.BAD_GATEWAY
    code = ErrorCode.MODEL_INVALID_RESPONSE


class ModelUnavailableError(ApiError):
    """O provedor está fora do ar, sem crédito, com limite estourado ou com chave inválida."""

    status_code = HTTPStatus.SERVICE_UNAVAILABLE
    code = ErrorCode.MODEL_UNAVAILABLE


class DailyQuotaExhaustedError(ModelUnavailableError):
    """A cota do dia do provedor acabou: tentar de novo hoje não adianta. Responde 503 com o
    código `daily_limit_reached`, o mesmo do teto do dia da API; a avaliação usa este tipo
    para parar com uma mensagem clara."""

    code = ErrorCode.DAILY_LIMIT_REACHED


class DailyLimitReachedError(ApiError):
    """O teto de análises do dia, de todos os visitantes, foi atingido."""

    status_code = HTTPStatus.SERVICE_UNAVAILABLE
    code = ErrorCode.DAILY_LIMIT_REACHED


class VisitorLimitError(ApiError):
    """O visitante usou todas as análises do dia."""

    status_code = HTTPStatus.TOO_MANY_REQUESTS
    code = ErrorCode.RATE_LIMITED


class CaptchaFailedError(ApiError):
    """O código do captcha falta, venceu, já foi usado ou foi recusado pela Cloudflare."""

    status_code = HTTPStatus.FORBIDDEN
    code = ErrorCode.CAPTCHA_FAILED


class RegionNotAvailableError(ApiError):
    """A análise não pode ser oferecida no país da pessoa (termos do plano grátis do Gemini)."""

    status_code = HTTPStatus.FORBIDDEN
    code = ErrorCode.REGION_NOT_AVAILABLE
