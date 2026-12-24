import json
from collections.abc import Iterator

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from starlette.requests import Request

from app.analysis.model_client import (
    ModelClient,
    ModelClientDep,
    ModelClientNotConfiguredError,
    ModelRequest,
    ModelRequirement,
    ModelResponse,
    get_model_client,
    parse_model_response,
)
from app.analysis.schemas import AnalysisRequest
from app.errors.exceptions import InvalidModelResponseError
from app.main import create_app
from tests.fake_model import FakeModelClient
from tests.settings import fake_settings

LEAK_MARKER = "CONTEUDO-SECRETO-DO-MODELO-42"
JOB_TEXT = "Vaga de desenvolvimento em Python com FastAPI, testes e boa documentação."


def _raw(*requirements: dict[str, object]) -> str:
    return json.dumps({"requirements": list(requirements)})


def _meets() -> dict[str, object]:
    return {"requirement": "Python", "status": "meets", "evidence_id": "a", "excerpt": "Python"}


def test_resposta_valida_e_lida() -> None:
    response = parse_model_response(_raw(_meets()))

    assert response.requirements == [
        ModelRequirement(requirement="Python", status="meets", evidence_id="a", excerpt="Python")
    ]


def test_lista_vazia_de_requisitos_e_valida() -> None:
    assert parse_model_response(_raw()) == ModelResponse(requirements=[])


@pytest.mark.parametrize("status", ["meets", "partial", "not_found"])
def test_status_validos(status: str) -> None:
    raw = _raw({"requirement": "Go", "status": status})

    assert parse_model_response(raw).requirements[0].status == status


def test_not_found_pode_vir_sem_prova_e_sem_trecho() -> None:
    raw = _raw({"requirement": "Go", "status": "not_found"})

    item = parse_model_response(raw).requirements[0]

    assert item.evidence_id is None
    assert item.excerpt is None


@pytest.mark.parametrize(
    "raw",
    [
        "isto nao e json",
        "",
        "[]",
        "null",
        '{"requirements": [',
        '{"outra": []}',
        json.dumps({"requirements": [{"requirement": "Go", "status": "talvez"}]}),
        json.dumps({"requirements": [{"requirement": "", "status": "meets"}]}),
        json.dumps({"requirements": [{"status": "meets"}]}),
        json.dumps({"requirements": [], "extra": 1}),
        json.dumps({"requirements": [{**_meets(), "url": "https://x.example"}]}),
        json.dumps({"requirements": [{**_meets(), "link": "https://x.example"}]}),
    ],
)
def test_resposta_fora_do_schema_levanta_erro(raw: str) -> None:
    with pytest.raises(InvalidModelResponseError):
        parse_model_response(raw)


@pytest.mark.parametrize(
    "raw",
    [
        f"{LEAK_MARKER} sem json",
        json.dumps({"requirements": [{"requirement": LEAK_MARKER, "status": "talvez"}]}),
        json.dumps({"requirements": [{**_meets(), "excerpt": LEAK_MARKER, "url": LEAK_MARKER}]}),
        json.dumps({LEAK_MARKER: 1}),
    ],
)
def test_mensagem_do_erro_nao_traz_o_conteudo_recebido(raw: str) -> None:
    with pytest.raises(InvalidModelResponseError) as info:
        parse_model_response(raw)

    assert LEAK_MARKER not in str(info.value)
    assert LEAK_MARKER not in repr(info.value)
    assert info.value.__cause__ is None


def test_erro_de_resposta_invalida_nao_guarda_a_excecao_original() -> None:
    with pytest.raises(InvalidModelResponseError) as info:
        parse_model_response(f"{LEAK_MARKER} sem json")

    assert info.value.__context__ is None


def test_modelo_nao_tem_campo_de_link() -> None:
    assert "url" not in ModelRequirement.model_fields
    assert "link" not in ModelRequirement.model_fields


@pytest.fixture
def app() -> Iterator[FastAPI]:
    application = create_app(fake_settings())

    @application.post("/test/analyses")
    async def analyses(payload: AnalysisRequest, client: ModelClientDep) -> dict[str, str]:
        request = ModelRequest(
            instructions="instrucoes",
            catalog="catalogo",
            job_message=payload.text,
            response_schema={},
        )
        output = await client.analyze(request)
        return {"raw": output.text}

    yield application
    application.dependency_overrides.clear()


def test_modelo_falso_e_entregue_pela_dependencia(app: FastAPI) -> None:
    fake = FakeModelClient(_raw(_meets()))
    as_client: ModelClient = fake
    app.dependency_overrides[get_model_client] = lambda: as_client

    response = TestClient(app).post("/test/analyses", json={"text": JOB_TEXT, "language": "en"})

    assert response.status_code == 200
    assert parse_model_response(response.json()["raw"]).requirements[0].requirement == "Python"
    assert [request.job_message for request in fake.requests] == [JOB_TEXT]


def test_sem_override_a_rota_devolve_erro_interno(app: FastAPI) -> None:
    client = TestClient(app, raise_server_exceptions=False)

    response = client.post("/test/analyses", json={"text": JOB_TEXT, "language": "pt"})

    assert response.status_code == 500
    assert response.json()["code"] == "internal_error"


def test_dependencia_sem_cliente_na_partida_levanta_erro_de_nao_configurado(
    app: FastAPI,
) -> None:
    request = Request({"type": "http", "app": app})

    with pytest.raises(ModelClientNotConfiguredError):
        get_model_client(request)
