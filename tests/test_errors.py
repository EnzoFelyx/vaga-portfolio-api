import logging
from collections.abc import AsyncIterator

import pytest
from fastapi import FastAPI, HTTPException
from fastapi.responses import StreamingResponse
from fastapi.testclient import TestClient
from pydantic import BaseModel, Field

from app.config import Settings
from app.errors.messages import ERROR_MESSAGES, ErrorCode
from app.main import create_app

LEAK_TEXT = "SEGREDO-ABC-123"
LEAK_ERROR = "detalhe-interno-secreto"
LEAK_BODY = "corpo-do-pedido-confidencial"


class _Payload(BaseModel):
    text: str = Field(max_length=5)


def _build_app() -> FastAPI:
    app = create_app(Settings(allowed_origin="https://site.example"))

    @app.post("/test/validate")
    async def validate(payload: _Payload) -> dict[str, str]:
        return {"text": payload.text}

    @app.post("/test/boom")
    async def boom(payload: dict[str, str]) -> None:  # `payload` só dá corpo ao pedido
        raise RuntimeError(LEAK_ERROR)

    @app.get("/test/boom-mid-stream")
    async def boom_mid_stream() -> StreamingResponse:
        async def chunks() -> AsyncIterator[bytes]:
            yield b"inicio"
            raise RuntimeError(LEAK_ERROR)

        return StreamingResponse(chunks())

    @app.get("/test/bad-request")
    async def bad_request() -> None:
        raise HTTPException(400, detail=LEAK_ERROR, headers={"X-Teste": "ok"})

    return app


@pytest.fixture
def client() -> TestClient:
    return TestClient(_build_app(), raise_server_exceptions=False)


def test_todos_os_codigos_de_erro_tem_mensagem() -> None:
    assert set(ERROR_MESSAGES) == set(ErrorCode)
    assert all(message.strip() for message in ERROR_MESSAGES.values())


def test_rota_inexistente_devolve_404_no_formato_unico(client: TestClient) -> None:
    response = client.get("/nao-existe")

    assert response.status_code == 404
    assert response.json() == {"code": "not_found", "message": "Endereço não encontrado."}


def test_metodo_nao_permitido_devolve_405_e_mantem_allow(client: TestClient) -> None:
    response = client.post("/health")

    assert response.status_code == 405
    assert response.json() == {
        "code": "method_not_allowed",
        "message": ERROR_MESSAGES[ErrorCode.METHOD_NOT_ALLOWED],
    }
    assert "GET" in response.headers["allow"]


def test_texto_longo_demais_devolve_422_sem_expor_o_texto(client: TestClient) -> None:
    response = client.post("/test/validate", json={"text": LEAK_TEXT})

    assert response.status_code == 422
    assert response.json() == {
        "code": "invalid_request",
        "message": ERROR_MESSAGES[ErrorCode.INVALID_REQUEST],
    }
    assert LEAK_TEXT not in response.text


def test_tipo_errado_devolve_422_sem_detail_input_nem_ctx(client: TestClient) -> None:
    response = client.post("/test/validate", json={"text": [LEAK_TEXT]})

    assert response.status_code == 422
    body = response.json()
    assert set(body) == {"code", "message"}
    assert body["code"] == "invalid_request"
    for forbidden in ("detail", "input", "ctx"):
        assert forbidden not in response.text
    assert LEAK_TEXT not in response.text


def test_corpo_que_nao_e_json_devolve_422_no_formato_unico(client: TestClient) -> None:
    response = client.post(
        "/test/validate", content=LEAK_TEXT, headers={"Content-Type": "application/json"}
    )

    assert response.status_code == 422
    assert set(response.json()) == {"code", "message"}
    assert LEAK_TEXT not in response.text


def test_erro_inesperado_devolve_500_sem_expor_o_detalhe(client: TestClient) -> None:
    response = client.post("/test/boom", json={"dado": LEAK_BODY})

    assert response.status_code == 500
    assert response.json() == {
        "code": "internal_error",
        "message": ERROR_MESSAGES[ErrorCode.INTERNAL_ERROR],
    }
    assert LEAK_ERROR not in response.text


def test_outro_erro_http_devolve_request_failed_sem_o_detail(client: TestClient) -> None:
    response = client.get("/test/bad-request")

    assert response.status_code == 400
    assert response.json() == {
        "code": "request_failed",
        "message": ERROR_MESSAGES[ErrorCode.REQUEST_FAILED],
    }
    assert LEAK_ERROR not in response.text
    assert response.headers["x-teste"] == "ok"


def test_falha_depois_de_iniciar_a_resposta_levanta_erro_generico_sem_a_mensagem(
    caplog: pytest.LogCaptureFixture,
) -> None:
    client = TestClient(_build_app())

    with caplog.at_level(logging.ERROR), pytest.raises(RuntimeError) as error:
        client.get("/test/boom-mid-stream")

    assert LEAK_ERROR not in str(error.value)
    assert error.value.__cause__ is None
    assert error.value.__suppress_context__
    assert "RuntimeError em GET /test/boom-mid-stream" in caplog.text
    assert LEAK_ERROR not in caplog.text


def test_erro_inesperado_registra_o_tipo_sem_detalhe_nem_corpo(
    client: TestClient, caplog: pytest.LogCaptureFixture
) -> None:
    with caplog.at_level(logging.ERROR):
        client.post("/test/boom", json={"dado": LEAK_BODY})

    assert "RuntimeError em POST /test/boom" in caplog.text
    assert LEAK_ERROR not in caplog.text
    assert LEAK_BODY not in caplog.text
