"""Cliente real do Gemini (SDK `google-genai`), atrás do `Protocol` `ModelClient`.

Usa `generateContent` com `store=False`, para o pedido não ficar guardado no Google. Falhas do
provedor viram erros de domínio sem a mensagem original: o corpo do erro do provedor pode ecoar o
pedido, que tem o texto da vaga. No log vão só o tipo do erro e o status.
"""

import asyncio
import logging

import httpx2
from google import genai
from google.genai import errors, types

from app.analysis.gemini_quota import is_daily_quota_exhausted, retry_delay_seconds
from app.analysis.gemini_reply import read_output
from app.analysis.model_client import ModelOutput, ModelRequest
from app.errors.exceptions import (
    ApiError,
    DailyQuotaExhaustedError,
    InvalidModelResponseError,
    ModelTimeoutError,
    ModelUnavailableError,
)

logger = logging.getLogger(__name__)

# Tempo limite no total da chamada, contando as novas tentativas (feitas aqui, não no SDK).
MODEL_TIMEOUT_SECONDS = 60.0
MAX_ATTEMPTS = 5
# Primeira espera quando o provedor não sugere uma; dobra a cada tentativa (2, 4, 8 e 16 s), porque
# a sobrecarga do Gemini costuma durar mais que alguns segundos. Acima do teto não vale esperar.
DEFAULT_RETRY_DELAY_SECONDS = 2.0
MAX_RETRY_DELAY_SECONDS = 20.0
# Saída esperada: até ~40 requisitos de ~100 tokens (~4 mil). O raciocínio também conta no
# limite, então a folga é de 4x; abaixo disso a resposta corta no meio e vira erro.
MAX_OUTPUT_TOKENS = 16_000
MILLISECONDS = 1000
HTTP_TOO_MANY_REQUESTS = 429
# Status do provedor que contam como demora (408 e 504), e não como indisponibilidade.
_TIMEOUT_STATUS_CODES = frozenset({408, 504})
_RETRYABLE_STATUS_CODES = frozenset({500, 502, 503})
_TIMEOUT_MESSAGE = "Tempo limite da chamada ao modelo"
# Nível de raciocínio do pedido. A avaliação grava este valor junto do resultado.
THINKING_LEVEL = types.ThinkingLevel.MEDIUM


def _config(request: ModelRequest) -> types.GenerateContentConfig:
    """Instruções e catálogo na instrução de sistema (prefixo estável); a vaga fica de fora.

    Sem `temperature`, `top_p`, `top_k` nem prefill: o modelo usa os padrões dele.
    """
    return types.GenerateContentConfig(
        system_instruction=[request.instructions, request.catalog],
        response_mime_type="application/json",
        response_json_schema=request.response_schema,
        thinking_config=types.ThinkingConfig(thinking_level=THINKING_LEVEL),
        max_output_tokens=MAX_OUTPUT_TOKENS,
        # Explícito: em projetos do Google criados desde 2026-10-26, o padrão é guardar o pedido.
        store=False,
    )


def _retry_delay(error: errors.APIError, attempt: int) -> float | None:
    """Espera antes da próxima tentativa, ou `None` se não vale tentar de novo."""
    if attempt >= MAX_ATTEMPTS:
        return None
    default_delay = DEFAULT_RETRY_DELAY_SECONDS * 2.0 ** (attempt - 1)
    if error.code == HTTP_TOO_MANY_REQUESTS:
        # Cota do dia esgotada: tentar de novo hoje não adianta.
        if is_daily_quota_exhausted(error.details):
            return None
        delay = retry_delay_seconds(error.details)
        if delay is None:
            return default_delay
        return delay if delay <= MAX_RETRY_DELAY_SECONDS else None
    return default_delay if error.code in _RETRYABLE_STATUS_CODES else None


class GeminiModelClient:
    """Cria o cliente do SDK uma vez; `aclose` o fecha ao desligar a API."""

    def __init__(
        self,
        *,
        api_key: str,
        model: str,
        timeout_seconds: float = MODEL_TIMEOUT_SECONDS,
        http_client: httpx2.AsyncClient | None = None,
    ) -> None:
        self._model = model
        self._timeout_seconds = timeout_seconds
        # A chave vai explícita (vale mais que `GOOGLE_API_KEY` do ambiente). `attempts=1` desliga
        # as novas tentativas do SDK: elas ficam em `_generate`, para respeitar a cota do dia.
        self._client = genai.Client(
            api_key=api_key,
            vertexai=False,
            http_options=types.HttpOptions(
                timeout=int(timeout_seconds * MILLISECONDS),
                retry_options=types.HttpRetryOptions(attempts=1),
                httpx_async_client=http_client,
            ),
        )

    async def _generate(
        self, request: ModelRequest, config: types.GenerateContentConfig
    ) -> types.GenerateContentResponse:
        attempt = 1
        while True:
            try:
                return await self._client.aio.models.generate_content(
                    model=self._model, contents=request.job_message, config=config
                )
            except errors.APIError as error:
                delay = _retry_delay(error, attempt)
                if delay is None:
                    raise
                logger.warning("Nova tentativa ao provedor (status %s)", error.code)
            await asyncio.sleep(delay)
            attempt += 1

    async def analyze(self, request: ModelRequest) -> ModelOutput:
        failure: ApiError
        # Fora do `try`: um erro de montagem do pedido é bug nosso, não resposta do provedor.
        config = _config(request)
        try:
            # O `asyncio.timeout` vale para a chamada inteira, novas tentativas incluídas.
            async with asyncio.timeout(self._timeout_seconds):
                response = await self._generate(request, config)
        except TimeoutError, httpx2.TimeoutException:
            failure = ModelTimeoutError(_TIMEOUT_MESSAGE)
        except errors.APIError as error:
            logger.warning("Falha do provedor: %s (status %s)", type(error).__name__, error.code)
            if error.code in _TIMEOUT_STATUS_CODES:
                failure = ModelTimeoutError(_TIMEOUT_MESSAGE)
            elif error.code == HTTP_TOO_MANY_REQUESTS and is_daily_quota_exhausted(error.details):
                failure = DailyQuotaExhaustedError("Cota do dia do provedor esgotada")
            else:
                failure = ModelUnavailableError("Provedor do modelo indisponível")
        except httpx2.HTTPError as error:
            logger.warning("Falha de conexão com o provedor: %s", type(error).__name__)
            failure = ModelUnavailableError("Provedor do modelo indisponível")
        except ValueError:
            # Status 200 com corpo que não é JSON ou fora do formato.
            failure = InvalidModelResponseError("Resposta do provedor não é JSON")
        else:
            return read_output(response)
        # Levantado fora do `except`: assim o erro de domínio não guarda a exceção do SDK em
        # `__context__` (ela carrega o pedido, com a chave e a vaga, e o corpo do erro).
        raise failure

    async def aclose(self) -> None:
        try:
            await self._client.aio.aclose()
        finally:
            self._client.close()
