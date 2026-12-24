"""Resposta 200 do provedor que não serve: vira 502 sem vazar, e o uso ainda é preservado."""

import logging

import pytest

from app.analysis.model_client import DiscardedResponseError, TokenUsage
from tests.gemini_fakes import (
    MODEL,
    PROVIDER_MARKER,
    call,
    reply_body,
    respond_ok,
    text_part,
    thought_part,
)
from tests.settings import FAKE_API_KEY

EXPECTED_USAGE = TokenUsage(10, 5, 3, 7)


def _no_candidates() -> dict[str, object]:
    body = reply_body([])
    body["candidates"] = []
    return body


def _blocked() -> dict[str, object]:
    body = _no_candidates()
    body["promptFeedback"] = {"blockReason": "SAFETY"}
    return body


def _blocked_with_candidate() -> dict[str, object]:
    body = reply_body([text_part(PROVIDER_MARKER)])
    body["promptFeedback"] = {"blockReason": "PROHIBITED_CONTENT"}
    return body


@pytest.mark.parametrize(
    "body",
    [
        reply_body([text_part(PROVIDER_MARKER)], finish_reason="SAFETY"),
        reply_body([text_part(PROVIDER_MARKER)], finish_reason="MAX_TOKENS"),
        reply_body([text_part(PROVIDER_MARKER)], finish_reason="RECITATION"),
        reply_body([text_part(PROVIDER_MARKER)], finish_reason="OTHER"),
        reply_body([text_part(PROVIDER_MARKER)], finish_reason=None),
        _blocked(),
        _blocked_with_candidate(),
        _no_candidates(),
        reply_body([thought_part(PROVIDER_MARKER)]),
        reply_body([]),
        reply_body([text_part("")]),
        {"usageMetadata": reply_body([])["usageMetadata"], "modelVersion": MODEL},
    ],
    ids=[
        "segurança",
        "max_tokens",
        "recitação",
        "outro",
        "sem finish_reason",
        "bloqueada",
        "bloqueada com candidato",
        "sem candidatos",
        "só raciocínio",
        "sem partes",
        "texto vazio",
        "sem lista de candidatos",
    ],
)
def test_resposta_descartada_preserva_o_uso_e_nao_vaza(
    body: dict[str, object], caplog: pytest.LogCaptureFixture
) -> None:
    caplog.set_level(logging.DEBUG)

    with pytest.raises(DiscardedResponseError) as info:
        call(respond_ok(body))

    assert info.value.usage == EXPECTED_USAGE
    for secret in (PROVIDER_MARKER, FAKE_API_KEY):
        assert secret not in caplog.text
        assert secret not in repr(info.value)
        assert secret not in str(info.value)


def test_resposta_descartada_sem_metadados_de_uso_tem_uso_zerado() -> None:
    body = reply_body([text_part("x")], finish_reason="MAX_TOKENS")
    del body["usageMetadata"]

    with pytest.raises(DiscardedResponseError) as info:
        call(respond_ok(body))

    assert info.value.usage == TokenUsage(0, 0, 0, 0)


def test_resposta_descartada_deixa_aviso_no_log_sem_o_conteudo(
    caplog: pytest.LogCaptureFixture,
) -> None:
    caplog.set_level(logging.INFO)

    with pytest.raises(DiscardedResponseError):
        call(respond_ok(reply_body([text_part(PROVIDER_MARKER)], finish_reason="SAFETY")))

    assert "descartada" in caplog.text
    assert PROVIDER_MARKER not in caplog.text
