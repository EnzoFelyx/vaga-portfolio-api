import asyncio
import json

import httpx2
import pytest

from app.analysis.model_client import TokenUsage
from app.errors.exceptions import InvalidModelResponseError
from tests.anthropic_fakes import (
    MODEL,
    SAMPLE_REQUEST,
    call,
    make_client,
    message_body,
    respond_ok,
    text_block,
)
from tests.settings import FAKE_API_KEY

FORBIDDEN_FIELDS = ["temperature", "top_p", "top_k", "tools", "thinking", "budget_tokens"]


def _capture_body() -> tuple[dict[str, object], httpx2.Request]:
    """Faz uma chamada e devolve o corpo JSON e o pedido que chegaram ao transporte."""
    seen: list[httpx2.Request] = []

    async def handler(request: httpx2.Request) -> httpx2.Response:
        seen.append(request)
        return httpx2.Response(200, json=message_body([text_block("{}")]))

    call(handler)
    body = json.loads(seen[0].content)
    assert isinstance(body, dict)
    return body, seen[0]


def test_pedido_vai_para_a_rota_de_mensagens_com_a_chave() -> None:
    _, request = _capture_body()

    assert request.url.path == "/v1/messages"
    # O SDK 2.x manda a chave como Bearer, não em `x-api-key`.
    assert request.headers["authorization"] == f"Bearer {FAKE_API_KEY}"


def test_pedido_leva_modelo_limite_e_formato_json_com_esforco_medio() -> None:
    body, _ = _capture_body()

    assert body["model"] == MODEL
    assert isinstance(body["max_tokens"], int)
    assert body["max_tokens"] > 0
    assert body["output_config"] == {
        "effort": "medium",
        "format": {"type": "json_schema", "schema": SAMPLE_REQUEST.response_schema},
    }


def test_prefixo_do_sistema_tem_dois_blocos_e_cache_so_no_ultimo() -> None:
    body, _ = _capture_body()

    assert body["system"] == [
        {"type": "text", "text": SAMPLE_REQUEST.instructions},
        {
            "type": "text",
            "text": SAMPLE_REQUEST.catalog,
            "cache_control": {"type": "ephemeral"},
        },
    ]


def test_vaga_vai_numa_unica_mensagem_do_usuario_sem_prefill() -> None:
    body, _ = _capture_body()

    assert body["messages"] == [{"role": "user", "content": SAMPLE_REQUEST.job_message}]


@pytest.mark.parametrize("field", FORBIDDEN_FIELDS)
def test_pedido_nao_leva_campos_que_o_modelo_nao_aceita(field: str) -> None:
    body, _ = _capture_body()

    assert field not in body
    assert field not in json.dumps(body)


def test_sucesso_devolve_o_texto_e_o_uso_de_tokens() -> None:
    output = call(respond_ok(message_body([text_block('{"requirements": []}')])))

    assert output.text == '{"requirements": []}'
    assert output.usage == TokenUsage(10, 5, 7, 3)


def test_uso_de_cache_ausente_vira_zero() -> None:
    usage: dict[str, int | None] = {
        "input_tokens": 10,
        "output_tokens": 5,
        "cache_read_input_tokens": None,
        "cache_creation_input_tokens": None,
    }

    output = call(respond_ok(message_body([text_block("{}")], usage=usage)))

    assert output.usage == TokenUsage(10, 5, 0, 0)


def test_bloco_de_raciocinio_e_ignorado() -> None:
    thinking: dict[str, object] = {"type": "thinking", "thinking": "pensando", "signature": "x"}

    output = call(respond_ok(message_body([thinking, text_block('{"a": 1}')])))

    assert output.text == '{"a": 1}'


def test_varios_blocos_de_texto_sao_concatenados() -> None:
    output = call(respond_ok(message_body([text_block('{"requirements"'), text_block(": []}")])))

    assert output.text == '{"requirements": []}'


@pytest.mark.parametrize(
    "stop_reason",
    ["refusal", "max_tokens", "schema_enforcement_failed", "pause_turn", "tool_use"],
)
def test_parada_diferente_de_fim_normal_e_resposta_invalida_mesmo_com_texto(
    stop_reason: str,
) -> None:
    body = message_body([text_block('{"requirements": []}')], stop_reason=stop_reason)

    with pytest.raises(InvalidModelResponseError):
        call(respond_ok(body))


def test_fim_normal_sem_bloco_de_texto_e_resposta_invalida() -> None:
    thinking: dict[str, object] = {"type": "thinking", "thinking": "so pensei", "signature": "x"}

    with pytest.raises(InvalidModelResponseError):
        call(respond_ok(message_body([thinking])))


def test_fim_normal_com_conteudo_vazio_e_resposta_invalida() -> None:
    with pytest.raises(InvalidModelResponseError):
        call(respond_ok(message_body([])))


def test_aclose_fecha_o_cliente_http() -> None:
    client, http_client = make_client(respond_ok(message_body([text_block("{}")])))
    assert not http_client.is_closed

    asyncio.run(client.aclose())

    assert http_client.is_closed
