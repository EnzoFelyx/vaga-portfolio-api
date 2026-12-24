"""Junta catálogo, modelo, validação da resposta e conferência dos trechos."""

import logging
import time

from app.analysis.model_client import (
    DiscardedResponseError,
    ModelClient,
    ModelResponse,
    TokenUsage,
    parse_model_response,
)
from app.analysis.pricing import estimate_cost_usd
from app.analysis.prompt import build_model_request, unescape_job_text
from app.analysis.schemas import AnalysisRequest, AnalysisResponse
from app.analysis.verify import verify_requirements
from app.catalog.schemas import Catalog
from app.errors.exceptions import ApiError, InvalidModelResponseError

logger = logging.getLogger(__name__)


def _log_usage(usage: TokenUsage, started: float) -> None:
    """Registra tokens, custo estimado e duração. Nunca o texto da vaga nem a resposta."""
    logger.info(
        "Chamada ao modelo: entrada=%d saída=%d cache_leitura=%d cache_gravação=%d "
        "custo_estimado_usd=%.6f duração_s=%.2f",
        usage.input_tokens,
        usage.output_tokens,
        usage.cache_read_tokens,
        usage.cache_write_tokens,
        estimate_cost_usd(usage),
        time.perf_counter() - started,
    )


def _restore_requirements(response: ModelResponse) -> ModelResponse:
    """Desfaz o escape da vaga só no nome do requisito. O trecho vem do portfólio e não muda."""
    return ModelResponse(
        requirements=[
            item.model_copy(update={"requirement": unescape_job_text(item.requirement)})
            for item in response.requirements
        ]
    )


async def analyze_job(
    request: AnalysisRequest, catalog: Catalog, client: ModelClient
) -> AnalysisResponse:
    """Analisa a vaga. Só `meets` e `partial` com trecho conferido na prova saem como tal."""
    model_request = build_model_request(catalog, request.text, request.language)
    started = time.perf_counter()
    try:
        output = await client.analyze(model_request)
    except ApiError as error:
        if isinstance(error, DiscardedResponseError):
            _log_usage(error.usage, started)
        logger.warning(
            "Falha na chamada ao modelo: %s após %.2f s",
            type(error).__name__,
            time.perf_counter() - started,
        )
        raise
    _log_usage(output.usage, started)
    try:
        parsed = parse_model_response(output.text)
    except InvalidModelResponseError:
        logger.warning("Resposta do modelo fora do schema")
        raise
    return AnalysisResponse(
        requirements=verify_requirements(_restore_requirements(parsed), catalog, request.language),
    )
