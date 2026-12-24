"""Apoio dos testes do cliente do Gemini: transporte falso (`httpx2.MockTransport`), sem rede."""

import asyncio
import json
from collections.abc import Callable, Coroutine

import httpx2

from app.analysis.gemini_client import GeminiModelClient
from app.analysis.model_client import ModelOutput, ModelRequest
from tests.settings import FAKE_API_KEY

Handler = Callable[[httpx2.Request], Coroutine[None, None, httpx2.Response]]

MODEL = "gemini-3.5-flash-lite"
# Texto que só existe no corpo do erro do provedor: não pode vazar para lugar nenhum.
PROVIDER_MARKER = "SEGREDO-DO-PROVEDOR-777"
SAMPLE_REQUEST = ModelRequest(
    instructions="Instruções fixas do teste.",
    catalog="Catálogo de teste.",
    job_message="Analyse the job posting below.\n<job_posting>\nVaga de teste.\n</job_posting>",
    response_schema={"type": "object", "properties": {}, "additionalProperties": False},
)
_QUOTA_FAILURE = "type.googleapis.com/google.rpc.QuotaFailure"
_RETRY_INFO = "type.googleapis.com/google.rpc.RetryInfo"


def reply_body(
    parts: list[dict[str, object]],
    *,
    finish_reason: str | None = "STOP",
    usage: dict[str, int] | None = None,
) -> dict[str, object]:
    """Corpo JSON de uma resposta de `generateContent` com um candidato."""
    default_usage = {
        "promptTokenCount": 17,
        "candidatesTokenCount": 5,
        "thoughtsTokenCount": 3,
        "cachedContentTokenCount": 7,
        "totalTokenCount": 25,
    }
    candidate: dict[str, object] = {"content": {"role": "model", "parts": parts}, "index": 0}
    if finish_reason is not None:
        candidate["finishReason"] = finish_reason
    return {
        "candidates": [candidate],
        "usageMetadata": usage if usage is not None else default_usage,
        "modelVersion": MODEL,
    }


def text_part(text: str) -> dict[str, object]:
    return {"text": text}


def thought_part(text: str) -> dict[str, object]:
    return {"text": text, "thought": True}


def respond_with(response: httpx2.Response) -> Handler:
    async def handler(request: httpx2.Request) -> httpx2.Response:
        return response

    return handler


def respond_ok(body: dict[str, object]) -> Handler:
    return respond_with(httpx2.Response(200, json=body))


def error_response(
    status: int,
    *,
    quota_id: str | None = None,
    retry_delay: str | None = None,
) -> httpx2.Response:
    """Erro do provedor no formato `google.rpc`, com o marcador na mensagem."""
    details: list[dict[str, object]] = []
    if quota_id is not None:
        details.append({"@type": _QUOTA_FAILURE, "violations": [{"quotaId": quota_id}]})
    if retry_delay is not None:
        details.append({"@type": _RETRY_INFO, "retryDelay": retry_delay})
    error: dict[str, object] = {"code": status, "message": PROVIDER_MARKER, "status": "ERROR"}
    if details:
        error["details"] = details
    return httpx2.Response(status, content=json.dumps({"error": error}))


def make_client(
    handler: Handler, *, timeout_seconds: float = 5.0
) -> tuple[GeminiModelClient, httpx2.AsyncClient]:
    http_client = httpx2.AsyncClient(transport=httpx2.MockTransport(handler))
    client = GeminiModelClient(
        api_key=FAKE_API_KEY,
        model=MODEL,
        timeout_seconds=timeout_seconds,
        http_client=http_client,
    )
    return client, http_client


async def _call(handler: Handler, timeout_seconds: float) -> ModelOutput:
    client, _ = make_client(handler, timeout_seconds=timeout_seconds)
    try:
        return await client.analyze(SAMPLE_REQUEST)
    finally:
        await client.aclose()


def call(handler: Handler, *, timeout_seconds: float = 5.0) -> ModelOutput:
    """Faz uma chamada completa ao cliente com o transporte falso e fecha o cliente."""
    return asyncio.run(_call(handler, timeout_seconds))
