"""Resposta 200 do provedor que não serve: vira 502 sem vazar, e o uso ainda vai para o log."""

import logging

import httpx2
import pytest

from app.analysis.model_client import DiscardedResponseError, TokenUsage
from app.errors.exceptions import InvalidModelResponseError
from tests.anthropic_fakes import (
    PROVIDER_MARKER,
    call,
    message_body,
    respond_ok,
    respond_with,
    text_block,
)
from tests.settings import FAKE_API_KEY

THINKING: dict[str, object] = {"type": "thinking", "thinking": PROVIDER_MARKER, "signature": "x"}
JSON_HEADERS = {"content-type": "application/json"}


@pytest.mark.parametrize(
    "body",
    [
        message_body([text_block(PROVIDER_MARKER)], stop_reason="refusal"),
        message_body([text_block(PROVIDER_MARKER)], stop_reason="max_tokens"),
        message_body([THINKING]),
        message_body([]),
    ],
    ids=["recusa", "max_tokens", "só raciocínio", "vazia"],
)
def test_resposta_descartada_carrega_so_o_uso(
    body: dict[str, object], caplog: pytest.LogCaptureFixture
) -> None:
    caplog.set_level(logging.INFO)

    with pytest.raises(DiscardedResponseError) as info:
        call(respond_ok(body))

    assert info.value.usage == TokenUsage(10, 5, 7, 3)
    assert PROVIDER_MARKER not in caplog.text
    assert PROVIDER_MARKER not in repr(info.value)


@pytest.mark.parametrize(
    "response",
    [
        httpx2.Response(200, text=PROVIDER_MARKER, headers=JSON_HEADERS),
        httpx2.Response(200, content=b"\xff\xfe" + PROVIDER_MARKER.encode(), headers=JSON_HEADERS),
        httpx2.Response(200, text=f"<html>{PROVIDER_MARKER}</html>"),
        httpx2.Response(200, json=[PROVIDER_MARKER]),
        httpx2.Response(200, json=None),
        httpx2.Response(200, json={"erro": PROVIDER_MARKER}),
        httpx2.Response(200, json={**message_body([]), "content": PROVIDER_MARKER}),
        httpx2.Response(200, json={**message_body([]), "content": None}),
        httpx2.Response(200, json={**message_body([text_block("{}")]), "usage": None}),
    ],
    ids=[
        "json quebrado",
        "bytes inválidos",
        "html",
        "lista",
        "null",
        "objeto estranho",
        "conteúdo em texto",
        "sem conteúdo",
        "sem uso",
    ],
)
def test_200_fora_do_formato_vira_resposta_invalida_sem_vazar(
    response: httpx2.Response, caplog: pytest.LogCaptureFixture
) -> None:
    caplog.set_level(logging.INFO)

    with pytest.raises(InvalidModelResponseError) as info:
        call(respond_with(response))

    assert info.value.__cause__ is None
    assert info.value.__context__ is None
    for secret in (PROVIDER_MARKER, FAKE_API_KEY):
        assert secret not in repr(info.value)
        assert secret not in caplog.text
