import pytest
from fastapi.testclient import TestClient

from app.analysis.gemini_client import GeminiModelClient
from app.main import create_app
from tests.settings import fake_settings


def test_ao_ligar_a_api_cria_o_cliente_real_do_modelo() -> None:
    app = create_app(fake_settings())

    with TestClient(app):
        assert isinstance(app.state.model_client, GeminiModelClient)


def test_ao_desligar_a_api_o_cliente_do_modelo_e_fechado(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    closed: list[GeminiModelClient] = []

    async def fake_aclose(self: GeminiModelClient) -> None:
        closed.append(self)

    monkeypatch.setattr(GeminiModelClient, "aclose", fake_aclose)
    app = create_app(fake_settings())

    with TestClient(app):
        assert closed == []
        client = app.state.model_client

    assert closed == [client]


def test_sem_ligar_o_lifespan_nao_ha_cliente_do_modelo() -> None:
    app = create_app(fake_settings())

    assert not hasattr(app.state, "model_client")
