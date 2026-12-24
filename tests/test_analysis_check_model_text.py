import asyncio

import pytest

from app.analysis.schemas import AnalysisRequest
from app.analysis.service import analyze_job, check_model_text
from app.errors.exceptions import InvalidModelResponseError
from tests.evaluation_support import TEXT_A, make_catalog, meets, not_found, reply
from tests.fake_model import FakeModelClient

PYTHON_PROOF = ("ev-python", "API em Python")


def test_desfaz_o_escape_da_vaga_no_nome_do_requisito() -> None:
    raw = reply(not_found("R&amp;D"), not_found("A &lt; B"), not_found("Python &amp;amp; Go"))

    checked = check_model_text(raw, make_catalog(), "pt")

    names = [item.requirement for item in checked.parsed.requirements]
    assert names == ["R&D", "A < B", "Python &amp; Go"]
    assert [item.requirement for item in checked.verified] == names


def test_nao_mexe_no_trecho_da_prova() -> None:
    raw = reply(meets("Python &amp; FastAPI", "ev-python", "API em Python"))

    checked = check_model_text(raw, make_catalog(), "pt")

    assert checked.parsed.requirements[0].excerpt == "API em Python"
    assert checked.verified[0].status == "meets"
    assert checked.verified[0].url == "https://site.example/projetos/api"


def test_trecho_que_nao_esta_na_prova_vira_nao_encontrado_na_parte_conferida() -> None:
    raw = reply(meets("Rust", *("ev-python", "Rust avançado")))

    checked = check_model_text(raw, make_catalog(), "pt")

    assert checked.parsed.requirements[0].status == "meets"
    assert checked.verified[0].status == "not_found"
    assert checked.verified[0].url is None


def test_lista_vazia_de_requisitos_e_aceita() -> None:
    checked = check_model_text(reply(), make_catalog(), "pt")

    assert checked.parsed.requirements == []
    assert checked.verified == []


@pytest.mark.parametrize("raw", ["", "não é json", "[]", '{"requirements": "x"}', '{"extra": 1}'])
def test_texto_fora_do_schema_levanta_erro(raw: str) -> None:
    with pytest.raises(InvalidModelResponseError):
        check_model_text(raw, make_catalog(), "pt")


def test_analyze_job_devolve_o_mesmo_que_check_model_text() -> None:
    raw = reply(meets("Python &amp; Go", *PYTHON_PROOF), not_found("Java"))
    catalog = make_catalog()

    response = asyncio.run(
        analyze_job(AnalysisRequest(text=TEXT_A, language="pt"), catalog, FakeModelClient(raw))
    )

    assert response.requirements == check_model_text(raw, catalog, "pt").verified
    assert response.requirements[0].requirement == "Python & Go"
