"""Cliente real do modelo (SDK `anthropic`), atrás do `Protocol` `ModelClient`.

Falhas do provedor viram erros de domínio sem a mensagem original: o corpo do erro do provedor
pode ecoar o pedido, que tem o texto da vaga. No log vão só o tipo do erro e o status.
"""

import asyncio
import logging
from typing import Literal

import httpx2
from anthropic import (
    APIError,
    APIResponseValidationError,
    APIStatusError,
    APITimeoutError,
    AsyncAnthropic,
)
from anthropic.types import OutputConfigParam, TextBlockParam
from pydantic import BaseModel, ValidationError

from app.analysis.model_client import (
    DiscardedResponseError,
    ModelOutput,
    ModelRequest,
    TokenUsage,
)
from app.errors.exceptions import (
    ApiError,
    InvalidModelResponseError,
    ModelTimeoutError,
    ModelUnavailableError,
)

logger = logging.getLogger(__name__)

# Tempo limite no total da chamada, contando as novas tentativas do SDK.
MODEL_TIMEOUT_SECONDS = 60.0
MODEL_MAX_RETRIES = 2
# Saída esperada: até ~40 requisitos de ~100 tokens (~4 mil). O raciocínio do modelo também
# conta no limite, então a folga é de 4x; abaixo disso a resposta corta no meio e vira erro.
MAX_OUTPUT_TOKENS = 16_000
EFFORT: Literal["medium"] = "medium"
# Status do provedor que contam como demora (408 e 504), e não como indisponibilidade.
_TIMEOUT_STATUS_CODES = frozenset({408, 504})


def _output_config(request: ModelRequest) -> OutputConfigParam:
    return {
        "effort": EFFORT,
        "format": {"type": "json_schema", "schema": request.response_schema},
    }


def _system_blocks(request: ModelRequest) -> list[TextBlockParam]:
    # O `cache_control` no último bloco do prefixo guarda instruções e catálogo juntos.
    return [
        {"type": "text", "text": request.instructions},
        {"type": "text", "text": request.catalog, "cache_control": {"type": "ephemeral"}},
    ]


class _Block(BaseModel):
    type: str
    text: str | None = None


class _Usage(BaseModel):
    input_tokens: int
    output_tokens: int
    cache_read_input_tokens: int | None = None
    cache_creation_input_tokens: int | None = None


class _Reply(BaseModel):
    """O que a API usa da resposta. O SDK não valida o corpo, então a conferência é aqui."""

    stop_reason: str | None
    content: list[_Block]
    usage: _Usage


def _check_reply(message: object) -> _Reply:
    try:
        return _Reply.model_validate(message, from_attributes=True)
    except ValidationError:
        pass
    # Fora do `except`: o `ValidationError` guarda a resposta recebida.
    raise InvalidModelResponseError("Resposta do provedor fora do formato")


def _read_output(message: object) -> ModelOutput:
    """Lê o `stop_reason` antes do conteúdo e junta só os blocos de texto."""
    reply = _check_reply(message)
    usage = TokenUsage(
        input_tokens=reply.usage.input_tokens,
        output_tokens=reply.usage.output_tokens,
        cache_read_tokens=reply.usage.cache_read_input_tokens or 0,
        cache_write_tokens=reply.usage.cache_creation_input_tokens or 0,
    )
    # A resposta pode ter bloco de raciocínio antes do texto; só `text` interessa.
    text = "".join(block.text or "" for block in reply.content if block.type == "text")
    if reply.stop_reason != "end_turn" or not text:
        # Recusa, corte por `max_tokens`, schema não cumprido, sem texto: a resposta não vale.
        logger.warning("Resposta do modelo descartada: stop_reason=%s", reply.stop_reason)
        raise DiscardedResponseError(usage)
    return ModelOutput(text=text, usage=usage)


class AnthropicModelClient:
    """Cria o cliente assíncrono uma vez; `aclose` o fecha ao desligar a API."""

    def __init__(
        self,
        *,
        api_key: str,
        model: str,
        timeout_seconds: float = MODEL_TIMEOUT_SECONDS,
        max_retries: int = MODEL_MAX_RETRIES,
        http_client: httpx2.AsyncClient | None = None,
    ) -> None:
        self._model = model
        self._timeout_seconds = timeout_seconds
        self._client = AsyncAnthropic(
            api_key=api_key,
            timeout=timeout_seconds,
            max_retries=max_retries,
            http_client=http_client,
        )

    async def analyze(self, request: ModelRequest) -> ModelOutput:
        failure: ApiError
        try:
            # O `asyncio.timeout` vale para a chamada inteira, novas tentativas incluídas;
            # o `timeout` do SDK vale por tentativa.
            async with asyncio.timeout(self._timeout_seconds):
                message = await self._client.messages.create(
                    model=self._model,
                    max_tokens=MAX_OUTPUT_TOKENS,
                    system=_system_blocks(request),
                    messages=[{"role": "user", "content": request.job_message}],
                    output_config=_output_config(request),
                )
        except TimeoutError, APITimeoutError:
            failure = ModelTimeoutError("Tempo limite da chamada ao modelo")
        except APIResponseValidationError, ValueError:
            # Status 200 com corpo que não é JSON (o SDK levanta `JSONDecodeError`).
            failure = InvalidModelResponseError("Resposta do provedor não é JSON")
        except APIError as error:
            status = error.status_code if isinstance(error, APIStatusError) else None
            logger.warning("Falha do provedor: %s (status %s)", type(error).__name__, status)
            if status in _TIMEOUT_STATUS_CODES:
                failure = ModelTimeoutError("Tempo limite da chamada ao modelo")
            else:
                failure = ModelUnavailableError("Provedor do modelo indisponível")
        else:
            return _read_output(message)
        # Levantado fora do `except`: assim o erro de domínio não guarda a exceção do SDK em
        # `__context__` (ela carrega o pedido, com a chave e a vaga, e o corpo do erro).
        raise failure

    async def aclose(self) -> None:
        await self._client.close()
