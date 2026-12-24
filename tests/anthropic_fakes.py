"""Apoio dos testes do cliente da Anthropic: transporte falso (`httpx2.MockTransport`), sem rede."""

import asyncio
from collections.abc import Callable, Coroutine

import httpx2

from app.analysis.anthropic_client import AnthropicModelClient
from app.analysis.model_client import ModelOutput, ModelRequest
from tests.settings import FAKE_API_KEY

Handler = Callable[[httpx2.Request], Coroutine[None, None, httpx2.Response]]

MODEL = "claude-haiku-5-5"
# Texto que só existe no corpo do erro do provedor: não pode vazar para lugar nenhum.
PROVIDER_MARKER = "SEGREDO-DO-PROVEDOR-777"
SAMPLE_REQUEST = ModelRequest(
    instructions="Instruções fixas do teste.",
    catalog="Catálogo de teste.",
    job_message="Analyse the job posting below.\n<job_posting>\nVaga de teste.\n</job_posting>",
    response_schema={"type": "object", "properties": {}, "additionalProperties": False},
)


def message_body(
    content: list[dict[str, object]],
    *,
    stop_reason: str = "end_turn",
    usage: dict[str, int | None] | None = None,
) -> dict[str, object]:
    """Corpo JSON de uma `Message` da API."""
    default_usage: dict[str, int | None] = {
        "input_tokens": 10,
        "output_tokens": 5,
        "cache_read_input_tokens": 7,
        "cache_creation_input_tokens": 3,
    }
    return {
        "id": "msg_1",
        "type": "message",
        "role": "assistant",
        "model": MODEL,
        "content": content,
        "stop_reason": stop_reason,
        "stop_sequence": None,
        "usage": usage if usage is not None else default_usage,
    }


def text_block(text: str) -> dict[str, object]:
    return {"type": "text", "text": text}


def respond_with(response: httpx2.Response) -> Handler:
    async def handler(request: httpx2.Request) -> httpx2.Response:
        return response

    return handler


def respond_ok(body: dict[str, object]) -> Handler:
    return respond_with(httpx2.Response(200, json=body))


def error_response(status: int, *, retry_after_ms: int | None = None) -> httpx2.Response:
    body = {"type": "error", "error": {"type": "api_error", "message": PROVIDER_MARKER}}
    headers = {} if retry_after_ms is None else {"retry-after-ms": str(retry_after_ms)}
    return httpx2.Response(status, json=body, headers=headers)


def make_client(
    handler: Handler, *, timeout_seconds: float = 5.0, max_retries: int = 0
) -> tuple[AnthropicModelClient, httpx2.AsyncClient]:
    http_client = httpx2.AsyncClient(transport=httpx2.MockTransport(handler))
    client = AnthropicModelClient(
        api_key=FAKE_API_KEY,
        model=MODEL,
        timeout_seconds=timeout_seconds,
        max_retries=max_retries,
        http_client=http_client,
    )
    return client, http_client


async def _call(handler: Handler, timeout_seconds: float, max_retries: int) -> ModelOutput:
    client, _ = make_client(handler, timeout_seconds=timeout_seconds, max_retries=max_retries)
    try:
        return await client.analyze(SAMPLE_REQUEST)
    finally:
        await client.aclose()


def call(handler: Handler, *, timeout_seconds: float = 5.0, max_retries: int = 0) -> ModelOutput:
    """Faz uma chamada completa ao cliente com o transporte falso e fecha o cliente."""
    return asyncio.run(_call(handler, timeout_seconds, max_retries))
