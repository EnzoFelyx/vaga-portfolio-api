"""API de teste para o uvicorn de verdade: catálogo real e modelo falso, sem rede."""

from fastapi import FastAPI

from app.analysis.model_client import ModelClient, get_model_client
from app.main import create_app
from tests.fake_model import FakeModelClient
from tests.settings import fake_settings

JOB_TEXT = "Vaga de teste com Python e FastAPI, para conferir o log. MARCADOR-DA-VAGA-31"
RAW_RESPONSE = (
    '{"requirements": [{"requirement": "Go", "status": "not_found", '
    '"evidence_id": null, "excerpt": null}]}'
)


def create_fake_model_app() -> FastAPI:
    # Montada duas vezes de propósito: a linha de uso não pode sair repetida.
    create_app(fake_settings())
    app = create_app(fake_settings())
    client: ModelClient = FakeModelClient(RAW_RESPONSE)
    app.dependency_overrides[get_model_client] = lambda: client
    return app
