import logging
from pathlib import Path

import pytest

from app.analysis.prompt import escape_job_text
from app.errors.messages import ERROR_MESSAGES, ErrorCode
from tests.endpoint_support import (
    EXCERPT_A,
    EXCERPT_B,
    JOB_MARKER,
    JOB_TEXT,
    URL_A,
    URL_B,
    post_analysis,
    raw_response,
    requirement,
)
from tests.fake_model import FakeModelClient
from tests.settings import FAKE_API_KEY


@pytest.mark.parametrize("status", ["meets", "partial"])
def test_trecho_literal_da_prova_sai_com_o_link_do_catalogo(tmp_path: Path, status: str) -> None:
    fake = FakeModelClient(raw_response(requirement("Python", status, "projeto-a", EXCERPT_A)))

    response = post_analysis(tmp_path, fake)

    assert response.status_code == 200
    assert response.json() == {
        "requirements": [
            {"requirement": "Python", "status": status, "excerpt": EXCERPT_A, "url": URL_A}
        ]
    }


def test_not_found_sai_sem_trecho_e_sem_link(tmp_path: Path) -> None:
    fake = FakeModelClient(raw_response(requirement("Go", "not_found")))

    response = post_analysis(tmp_path, fake)

    assert response.status_code == 200
    assert response.json() == {
        "requirements": [{"requirement": "Go", "status": "not_found", "excerpt": None, "url": None}]
    }


@pytest.mark.parametrize(
    "name", ["Menos de 2 anos: < 2", "R&D", "Escrever &lt; em HTML", "a &amp; b", "<b>Go</b>"]
)
def test_requisito_copiado_da_vaga_volta_como_foi_escrito(tmp_path: Path, name: str) -> None:
    fake = FakeModelClient(raw_response(requirement(escape_job_text(name), "not_found")))

    response = post_analysis(tmp_path, fake, text=f"{JOB_TEXT} {name}")

    assert escape_job_text(name) in fake.requests[0].job_message
    assert response.json()["requirements"][0]["requirement"] == name


def test_trecho_do_portfolio_nao_passa_pela_troca(tmp_path: Path) -> None:
    raw = raw_response(requirement("Python", "meets", "projeto-a", "Python &amp; FastAPI"))

    response = post_analysis(tmp_path, FakeModelClient(raw))

    assert response.json()["requirements"][0]["status"] == "not_found"


def test_vaga_sem_requisitos_devolve_lista_vazia(tmp_path: Path) -> None:
    response = post_analysis(tmp_path, FakeModelClient(raw_response()))

    assert response.status_code == 200
    assert response.json() == {"requirements": []}


@pytest.mark.parametrize(
    ("evidence_id", "excerpt"),
    [
        ("projeto-a", "Experiência de dez anos com Rust"),
        ("projeto-inexistente", EXCERPT_A),
        ("projeto-a", EXCERPT_B),
    ],
    ids=["trecho inventado", "prova inexistente", "trecho de outra prova"],
)
def test_prova_nao_conferida_vira_not_found(tmp_path: Path, evidence_id: str, excerpt: str) -> None:
    fake = FakeModelClient(raw_response(requirement("Python", "meets", evidence_id, excerpt)))

    response = post_analysis(tmp_path, fake)

    assert response.status_code == 200
    assert response.json() == {
        "requirements": [
            {"requirement": "Python", "status": "not_found", "excerpt": None, "url": None}
        ]
    }


def test_so_o_requisito_sem_prova_conferida_cai_para_not_found(tmp_path: Path) -> None:
    fake = FakeModelClient(
        raw_response(
            requirement("Python", "meets", "projeto-a", EXCERPT_A),
            requirement("Rust", "meets", "projeto-b", "Rust em produção"),
            requirement("React Native", "partial", "projeto-b", EXCERPT_B),
        )
    )

    items = post_analysis(tmp_path, fake).json()["requirements"]

    assert [(item["requirement"], item["status"], item["url"]) for item in items] == [
        ("Python", "meets", URL_A),
        ("Rust", "not_found", None),
        ("React Native", "partial", URL_B),
    ]


@pytest.mark.parametrize(
    "raw",
    [
        "isto não é json",
        raw_response(
            {**requirement("Python", "meets", "projeto-a", EXCERPT_A), "url": "https://m"}
        ),
        raw_response(requirement("Python", "talvez", "projeto-a", EXCERPT_A)),
    ],
    ids=["json inválido", "campo extra url", "status desconhecido"],
)
def test_resposta_do_modelo_fora_do_formato_vira_502(tmp_path: Path, raw: str) -> None:
    response = post_analysis(tmp_path, FakeModelClient(raw))

    assert response.status_code == 502
    assert response.json() == {
        "code": ErrorCode.MODEL_INVALID_RESPONSE,
        "message": ERROR_MESSAGES[ErrorCode.MODEL_INVALID_RESPONSE],
    }


def test_idioma_en_leva_o_catalogo_em_ingles_ao_modelo(tmp_path: Path) -> None:
    fake = FakeModelClient(raw_response(requirement("Python", "meets", "projeto-a", "FastAPI")))

    response = post_analysis(tmp_path, fake, language="en")

    assert response.status_code == 200
    assert response.json()["requirements"][0]["status"] == "meets"
    catalog = fake.requests[0].catalog
    assert "I built an API in Python with FastAPI." in catalog
    assert "Construí" not in catalog


def test_idioma_pt_leva_o_catalogo_em_portugues_ao_modelo(tmp_path: Path) -> None:
    fake = FakeModelClient(raw_response())

    post_analysis(tmp_path, fake, language="pt")

    assert EXCERPT_A in fake.requests[0].catalog
    assert "I built an API" not in fake.requests[0].catalog


def test_texto_curto_devolve_422_e_nao_chama_o_modelo(tmp_path: Path) -> None:
    fake = FakeModelClient(raw_response())

    response = post_analysis(tmp_path, fake, text="curta")

    assert response.status_code == 422
    assert response.json()["code"] == ErrorCode.TEXT_TOO_SHORT
    assert fake.requests == []


def test_sucesso_registra_uma_linha_com_uso_e_custo_sem_dados_sensiveis(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    caplog.set_level(logging.DEBUG)
    raw = raw_response(requirement("Python", "meets", "projeto-a", EXCERPT_A))

    post_analysis(tmp_path, FakeModelClient(raw))

    lines = [line for line in caplog.text.splitlines() if "Chamada ao modelo:" in line]
    assert len(lines) == 1
    parts = ("entrada=100", "saída=50", "cache_leitura=2000", "custo_estimado_usd=", "duração_s=")
    for part in parts:
        assert part in lines[0]
    for secret in (JOB_MARKER, raw, EXCERPT_A, FAKE_API_KEY):
        assert secret not in caplog.text
