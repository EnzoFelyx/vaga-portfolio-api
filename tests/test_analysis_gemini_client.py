import asyncio
import json
import logging

import httpx2
import pytest

from app.analysis.gemini_client import THINKING_LEVEL
from app.analysis.model_client import TokenUsage
from tests.gemini_fakes import (
    MODEL,
    SAMPLE_REQUEST,
    call,
    make_client,
    reply_body,
    respond_ok,
    text_part,
    thought_part,
)
from tests.settings import FAKE_API_KEY

FORBIDDEN_FIELDS = ["temperature", "topP", "topK", "top_p", "top_k", "tools"]


def _capture() -> tuple[dict[str, object], httpx2.Request]:
    """Faz uma chamada e devolve o corpo JSON e o pedido que chegaram ao transporte."""
    seen: list[httpx2.Request] = []

    async def handler(request: httpx2.Request) -> httpx2.Response:
        seen.append(request)
        return httpx2.Response(200, json=reply_body([text_part("{}")]))

    call(handler)
    body = json.loads(seen[0].content)
    assert isinstance(body, dict)
    return body, seen[0]


def _generation_config(body: dict[str, object]) -> dict[str, object]:
    config = body["generationConfig"]
    assert isinstance(config, dict)
    return config


def test_pedido_vai_para_o_modelo_com_a_chave_no_cabecalho() -> None:
    _, request = _capture()

    assert request.url.path.endswith(f"/models/{MODEL}:generateContent")
    assert request.headers["x-goog-api-key"] == FAKE_API_KEY
    assert FAKE_API_KEY not in str(request.url)


def test_instrucao_de_sistema_tem_instrucoes_e_catalogo() -> None:
    body, _ = _capture()

    system = body["systemInstruction"]
    assert isinstance(system, dict)
    assert [part["text"] for part in system["parts"]] == [
        SAMPLE_REQUEST.instructions,
        SAMPLE_REQUEST.catalog,
    ]


def test_vaga_vai_so_no_conteudo_do_usuario_e_fora_do_sistema() -> None:
    body, _ = _capture()

    assert body["contents"] == [{"role": "user", "parts": [{"text": SAMPLE_REQUEST.job_message}]}]
    assert "Vaga de teste." not in json.dumps(body["systemInstruction"])


def test_pedido_nao_fica_guardado_no_google() -> None:
    body, _ = _capture()

    assert body["store"] is False


def test_pedido_pede_json_com_o_schema_da_resposta() -> None:
    config = _generation_config(_capture()[0])

    assert config["responseMimeType"] == "application/json"
    assert config["responseJsonSchema"] == SAMPLE_REQUEST.response_schema


def test_pedido_usa_raciocinio_medio_e_limite_de_saida() -> None:
    config = _generation_config(_capture()[0])

    thinking = config["thinkingConfig"]
    assert isinstance(thinking, dict)
    # O SDK 3.12 serializa este campo em snake_case; a API aceita as duas grafias.
    assert thinking == {"thinking_level": "MEDIUM"}
    assert isinstance(config["maxOutputTokens"], int)
    assert config["maxOutputTokens"] > 0


def test_nivel_de_raciocinio_exportado_e_o_mesmo_enviado_ao_provedor() -> None:
    config = _generation_config(_capture()[0])

    assert THINKING_LEVEL.value == "MEDIUM"
    assert config["thinkingConfig"] == {"thinking_level": THINKING_LEVEL.value}


@pytest.mark.parametrize("field", FORBIDDEN_FIELDS)
def test_pedido_nao_leva_campos_que_o_modelo_nao_deve_receber(field: str) -> None:
    body, _ = _capture()

    assert field not in json.dumps(body)


def test_sucesso_devolve_o_texto_e_o_uso_de_tokens() -> None:
    output = call(respond_ok(reply_body([text_part('{"requirements": []}')])))

    assert output.text == '{"requirements": []}'
    # prompt 17 - cache 7 = 10; saída 5; raciocínio 3; cache 7.
    assert output.usage == TokenUsage(10, 5, 3, 7)


def test_uso_ausente_vira_zero() -> None:
    body = reply_body([text_part("{}")])
    del body["usageMetadata"]

    output = call(respond_ok(body))

    assert output.usage == TokenUsage(0, 0, 0, 0)


def test_campos_de_uso_ausentes_viram_zero() -> None:
    body = reply_body([text_part("{}")], usage={"promptTokenCount": 10, "candidatesTokenCount": 5})

    output = call(respond_ok(body))

    assert output.usage == TokenUsage(10, 5, 0, 0)


def test_parte_de_raciocinio_e_ignorada() -> None:
    output = call(respond_ok(reply_body([thought_part("pensando"), text_part('{"a": 1}')])))

    assert output.text == '{"a": 1}'


def test_varias_partes_de_texto_sao_concatenadas() -> None:
    body = reply_body([text_part('{"requirements"'), text_part(": []}")])

    assert call(respond_ok(body)).text == '{"requirements": []}'


def test_log_de_sucesso_nao_tem_chave_nem_vaga(caplog: pytest.LogCaptureFixture) -> None:
    caplog.set_level(logging.DEBUG)

    call(respond_ok(reply_body([text_part("{}")])))

    assert FAKE_API_KEY not in caplog.text
    assert "Vaga de teste." not in caplog.text


def test_aclose_termina_sem_erro_e_deixa_o_cliente_http_injetado_aberto() -> None:
    client, http_client = make_client(respond_ok(reply_body([text_part("{}")])))

    asyncio.run(client.aclose())

    # O SDK não fecha o cliente HTTP que recebeu de fora: quem o criou é quem o fecha.
    assert not http_client.is_closed
    asyncio.run(http_client.aclose())
