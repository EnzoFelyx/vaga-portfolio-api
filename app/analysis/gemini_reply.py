"""Lê a resposta do Gemini: motivo de término antes do texto, e o uso de tokens."""

import logging

from google.genai import types

from app.analysis.model_client import DiscardedResponseError, ModelOutput, TokenUsage

logger = logging.getLogger(__name__)


def read_usage(response: types.GenerateContentResponse) -> TokenUsage:
    """Tokens da chamada. O `prompt_token_count` do Gemini já inclui os tokens do cache."""
    metadata = response.usage_metadata
    if metadata is None:
        return TokenUsage(input_tokens=0, output_tokens=0)
    cached = metadata.cached_content_token_count or 0
    return TokenUsage(
        input_tokens=max((metadata.prompt_token_count or 0) - cached, 0),
        output_tokens=metadata.candidates_token_count or 0,
        reasoning_tokens=metadata.thoughts_token_count or 0,
        cache_read_tokens=cached,
    )


def _joined_text(candidate: types.Candidate) -> str:
    """Junta só as partes de texto da resposta; parte de raciocínio (`thought`) fica de fora."""
    parts = candidate.content.parts if candidate.content and candidate.content.parts else []
    return "".join(part.text or "" for part in parts if not part.thought)


def read_output(response: types.GenerateContentResponse) -> ModelOutput:
    """Confere bloqueio e `finish_reason` antes do texto.

    Bloqueio de segurança, corte por limite, sem candidato ou sem texto viram
    `DiscardedResponseError` (502), com o uso, porque os tokens contam na cota.
    """
    usage = read_usage(response)
    feedback = response.prompt_feedback
    blocked = feedback is not None and feedback.block_reason is not None
    candidate = response.candidates[0] if response.candidates else None
    if blocked or candidate is None:
        logger.warning("Resposta do modelo descartada: bloqueada ou sem candidato")
        raise DiscardedResponseError(usage)
    if candidate.finish_reason != types.FinishReason.STOP:
        # Só o nome do enum vai para o log, nunca o conteúdo.
        logger.warning("Resposta do modelo descartada: finish_reason=%s", candidate.finish_reason)
        raise DiscardedResponseError(usage)
    text = _joined_text(candidate)
    if not text:
        logger.warning("Resposta do modelo descartada: sem texto (só raciocínio ou vazia)")
        raise DiscardedResponseError(usage)
    return ModelOutput(text=text, usage=usage)
