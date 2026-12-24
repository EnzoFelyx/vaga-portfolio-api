"""Contrato da API contra o uvicorn de verdade: saúde, análise, validação, 404 e CORS."""

import httpx2
import pytest

from app.limits import MAX_JOB_TEXT_LENGTH
from tests.integration.conftest import REQUEST_TIMEOUT_SECONDS, Service
from tests.settings import ALLOWED_ORIGIN

VALID_TEXT = "Vaga de teste com Python e FastAPI, para a análise de integração. " * 2
ACCENTED_TEXT = (
    "Procuramos pessoa desenvolvedora: ação, coração, café, São João, Ünïcödé 日本語 🚀. " * 2
)


def test_saude(service: Service) -> None:
    response = httpx2.get(f"{service.base_url}/health", timeout=REQUEST_TIMEOUT_SECONDS)

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_analise_bem_sucedida(service: Service) -> None:
    response = service.post_analysis(VALID_TEXT, ip=service.new_ip())

    assert response.status_code == 200
    assert response.json() == {
        "requirements": [{"requirement": "Go", "status": "not_found", "excerpt": None, "url": None}]
    }


@pytest.mark.parametrize(
    ("text", "status", "code"),
    [
        ("", 422, "text_too_short"),
        ("   \n\t ", 422, "text_too_short"),
        ("curta", 422, "text_too_short"),
        ("a" * (MAX_JOB_TEXT_LENGTH + 1), 422, "text_too_long"),
        ("a" * MAX_JOB_TEXT_LENGTH, 200, None),
        (ACCENTED_TEXT, 200, None),
    ],
    ids=["vazia", "só espaços", "curta", "um acima do limite", "no limite", "com acentos"],
)
def test_tamanhos_da_vaga(service: Service, text: str, status: int, code: str | None) -> None:
    response = service.post_analysis(text, ip=service.new_ip())

    assert response.status_code == status
    if code is not None:
        assert response.json()["code"] == code


def test_idioma_invalido_e_422_sem_ecoar_o_pedido(service: Service) -> None:
    response = service.post_analysis(VALID_TEXT, ip=service.new_ip(), language="xx")

    assert response.status_code == 422
    assert response.json()["code"] == "invalid_request"
    assert VALID_TEXT not in response.text


def test_rota_inexistente_e_404_no_formato_unico(service: Service) -> None:
    response = httpx2.get(f"{service.base_url}/nao-existe", timeout=REQUEST_TIMEOUT_SECONDS)

    assert response.status_code == 404
    assert response.json()["code"] == "not_found"


def test_cors_da_origem_permitida(service: Service) -> None:
    response = httpx2.get(
        f"{service.base_url}/health",
        headers={"Origin": ALLOWED_ORIGIN},
        timeout=REQUEST_TIMEOUT_SECONDS,
    )

    assert response.headers["access-control-allow-origin"] == ALLOWED_ORIGIN


def test_cors_nao_libera_outra_origem(service: Service) -> None:
    response = httpx2.get(
        f"{service.base_url}/health",
        headers={"Origin": "https://outro.example"},
        timeout=REQUEST_TIMEOUT_SECONDS,
    )

    assert "access-control-allow-origin" not in response.headers


def test_pre_voo_da_origem_permitida(service: Service) -> None:
    response = httpx2.options(
        f"{service.base_url}/analyses",
        headers={
            "Origin": ALLOWED_ORIGIN,
            "Access-Control-Request-Method": "POST",
            "Access-Control-Request-Headers": "content-type",
        },
        timeout=REQUEST_TIMEOUT_SECONDS,
    )

    assert response.status_code == 200
    assert response.headers["access-control-allow-origin"] == ALLOWED_ORIGIN
    assert "POST" in response.headers["access-control-allow-methods"]


def test_erro_de_validacao_sai_com_cors(service: Service) -> None:
    response = httpx2.post(
        f"{service.base_url}/analyses",
        json={"text": "curta", "language": "pt"},
        headers={"Origin": ALLOWED_ORIGIN},
        timeout=REQUEST_TIMEOUT_SECONDS,
    )

    assert response.status_code == 422
    assert response.headers["access-control-allow-origin"] == ALLOWED_ORIGIN
