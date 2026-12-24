import pytest
from pydantic import ValidationError

from app.analysis.schemas import AnalysisRequest, AnalysisResponse, RequirementResult
from app.limits import (
    MAX_JOB_TEXT_LENGTH,
    MIN_JOB_TEXT_LENGTH,
    TEXT_TOO_LONG_ERROR_TYPE,
    TEXT_TOO_SHORT_ERROR_TYPE,
)

JOB_TEXT = "Vaga de desenvolvimento em Python com FastAPI, testes e boa documentação."


def _error_types(error: ValidationError) -> list[str]:
    return [problem["type"] for problem in error.errors()]


def test_limite_de_texto_e_10_mil_caracteres() -> None:
    assert MAX_JOB_TEXT_LENGTH == 10_000


@pytest.mark.parametrize("language", ["pt", "en"])
def test_idiomas_aceitos(language: str) -> None:
    request = AnalysisRequest.model_validate({"text": JOB_TEXT, "language": language})

    assert request.language == language


@pytest.mark.parametrize("language", ["es", "PT", "", "pt-BR"])
def test_idioma_invalido_e_recusado(language: str) -> None:
    with pytest.raises(ValidationError) as info:
        AnalysisRequest.model_validate({"text": JOB_TEXT, "language": language})

    assert _error_types(info.value) == ["literal_error"]


def test_campo_extra_na_entrada_e_recusado() -> None:
    with pytest.raises(ValidationError) as info:
        AnalysisRequest.model_validate({"text": JOB_TEXT, "language": "pt", "extra": 1})

    assert _error_types(info.value) == ["extra_forbidden"]


def test_minimo_de_texto_e_50_caracteres() -> None:
    assert MIN_JOB_TEXT_LENGTH == 50


@pytest.mark.parametrize(
    "text",
    [
        "a" * MIN_JOB_TEXT_LENGTH,
        "é" * MIN_JOB_TEXT_LENGTH,
        "a" * 24 + "\n\t" + "a" * 24,  # quebra de linha e tab no meio contam
        "  " + "a" * MIN_JOB_TEXT_LENGTH + "\n",
    ],
)
def test_texto_no_minimo_e_aceito_sem_mudar(text: str) -> None:
    assert AnalysisRequest(text=text, language="pt").text == text


@pytest.mark.parametrize(
    "text",
    [
        "",
        " ",
        "   \n\t  ",
        "Python",
        "a" * (MIN_JOB_TEXT_LENGTH - 1),
        "  \n" + "a" * (MIN_JOB_TEXT_LENGTH - 1) + " \t ",
        "\u200b" * MIN_JOB_TEXT_LENGTH,
        "a" * (MIN_JOB_TEXT_LENGTH - 1) + "\u200b\x00\ufeff",
        "\u200b " + "a" * (MIN_JOB_TEXT_LENGTH - 1) + " \u200b",
    ],
)
def test_texto_abaixo_do_minimo_tem_tipo_text_too_short(text: str) -> None:
    with pytest.raises(ValidationError) as info:
        AnalysisRequest(text=text, language="pt")

    assert _error_types(info.value) == [TEXT_TOO_SHORT_ERROR_TYPE]
    assert TEXT_TOO_SHORT_ERROR_TYPE == "text_too_short"


def test_texto_no_limite_e_aceito() -> None:
    request = AnalysisRequest(text="a" * MAX_JOB_TEXT_LENGTH, language="pt")

    assert len(request.text) == MAX_JOB_TEXT_LENGTH


def test_texto_acima_do_limite_tem_tipo_text_too_long() -> None:
    with pytest.raises(ValidationError) as info:
        AnalysisRequest(text="a" * (MAX_JOB_TEXT_LENGTH + 1), language="pt")

    assert _error_types(info.value) == [TEXT_TOO_LONG_ERROR_TYPE]
    assert TEXT_TOO_LONG_ERROR_TYPE == "text_too_long"


def test_limite_conta_caracteres_e_nao_bytes() -> None:
    # "é" e o emoji ocupam mais de um byte, mas contam como um caractere.
    text = "é" * (MAX_JOB_TEXT_LENGTH - 1) + "😀"

    assert len(AnalysisRequest(text=text, language="pt").text) == MAX_JOB_TEXT_LENGTH


def test_texto_com_emoji_acima_do_limite_e_recusado() -> None:
    with pytest.raises(ValidationError) as info:
        AnalysisRequest(text="😀" * (MAX_JOB_TEXT_LENGTH + 1), language="en")

    assert _error_types(info.value) == [TEXT_TOO_LONG_ERROR_TYPE]


@pytest.mark.parametrize("text", [JOB_TEXT + "\ud83d", "\ude00" + JOB_TEXT])
def test_texto_com_emoji_cortado_ao_meio_e_recusado(text: str) -> None:
    with pytest.raises(ValidationError) as info:
        AnalysisRequest(text=text, language="pt")

    assert _error_types(info.value) == ["value_error"]


@pytest.mark.parametrize("status", ["meets", "partial"])
def test_status_com_prova_levam_trecho_e_link(status: str) -> None:
    result = RequirementResult.model_validate(
        {"requirement": "Python", "status": status, "excerpt": "Python", "url": "https://a.co/x"}
    )

    assert result.status == status


def test_not_found_sem_trecho_nem_link_e_valido() -> None:
    result = RequirementResult(requirement="Python", status="not_found")

    assert result.excerpt is None
    assert result.url is None


@pytest.mark.parametrize(
    "data",
    [
        {"status": "meets"},
        {"status": "partial", "excerpt": "Python"},
        {"status": "meets", "url": "https://a.co/x"},
        {"status": "not_found", "excerpt": "Python"},
        {"status": "not_found", "url": "https://a.co/x"},
    ],
)
def test_resultado_que_quebra_o_invariante_e_recusado(data: dict[str, str]) -> None:
    with pytest.raises(ValidationError):
        RequirementResult.model_validate({"requirement": "Python", **data})


def test_status_invalido_no_resultado_e_recusado() -> None:
    with pytest.raises(ValidationError):
        RequirementResult.model_validate({"requirement": "Python", "status": "yes"})


def test_campo_extra_no_resultado_e_recusado() -> None:
    with pytest.raises(ValidationError):
        RequirementResult.model_validate(
            {"requirement": "Python", "status": "not_found", "evidence_id": "x"}
        )


def test_requisito_vazio_no_resultado_e_recusado() -> None:
    with pytest.raises(ValidationError):
        RequirementResult(requirement="", status="not_found")


def test_resposta_sem_requisitos_e_valida() -> None:
    assert AnalysisResponse(requirements=[]).requirements == []


def test_campo_extra_na_resposta_e_recusado() -> None:
    with pytest.raises(ValidationError):
        AnalysisResponse.model_validate({"requirements": [], "debug": True})
