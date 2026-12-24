import pytest
from fastapi.testclient import TestClient

from app.analysis.schemas import AnalysisRequest
from app.config import Settings
from app.errors.messages import ERROR_MESSAGES, ErrorCode
from app.limits import MAX_JOB_TEXT_LENGTH, MIN_JOB_TEXT_LENGTH
from app.main import create_app

MARKER = "MARCADOR-UNICO-DA-VAGA-9731"
JOB_TEXT = f"{MARKER}: vaga de desenvolvimento em Python com FastAPI."


def _client() -> TestClient:
    app = create_app(Settings(allowed_origin="https://site.example"))

    @app.post("/test/analyses")
    async def analyses(payload: AnalysisRequest) -> dict[str, int]:
        return {"length": len(payload.text)}

    return TestClient(app)


def _text_of(length: int) -> str:
    return MARKER + "a" * (length - len(MARKER))


def test_texto_no_limite_responde_200() -> None:
    response = _client().post(
        "/test/analyses", json={"text": _text_of(MAX_JOB_TEXT_LENGTH), "language": "pt"}
    )

    assert response.status_code == 200
    assert response.json() == {"length": MAX_JOB_TEXT_LENGTH}


def test_texto_com_acentos_no_limite_responde_200() -> None:
    text = ("ação é válida " * 1000)[:MAX_JOB_TEXT_LENGTH]

    response = _client().post("/test/analyses", json={"text": text, "language": "pt"})

    assert response.status_code == 200
    assert response.json() == {"length": MAX_JOB_TEXT_LENGTH}


def test_texto_acima_do_limite_devolve_text_too_long() -> None:
    response = _client().post(
        "/test/analyses", json={"text": _text_of(MAX_JOB_TEXT_LENGTH + 1), "language": "pt"}
    )

    assert response.status_code == 422
    assert response.json() == {
        "code": "text_too_long",
        "message": ERROR_MESSAGES[ErrorCode.TEXT_TOO_LONG],
    }
    assert "10.000" in response.json()["message"]


def test_texto_acima_do_limite_nao_vaza_o_texto() -> None:
    response = _client().post(
        "/test/analyses", json={"text": _text_of(MAX_JOB_TEXT_LENGTH + 1), "language": "pt"}
    )

    assert MARKER not in response.text


def test_texto_no_minimo_responde_200() -> None:
    response = _client().post(
        "/test/analyses", json={"text": _text_of(MIN_JOB_TEXT_LENGTH), "language": "pt"}
    )

    assert response.status_code == 200
    assert response.json() == {"length": MIN_JOB_TEXT_LENGTH}


@pytest.mark.parametrize(
    "text", ["", "  \n ", "\u200b" * MIN_JOB_TEXT_LENGTH, _text_of(MIN_JOB_TEXT_LENGTH - 1)]
)
def test_texto_abaixo_do_minimo_devolve_text_too_short_sem_vazar(text: str) -> None:
    response = _client().post("/test/analyses", json={"text": text, "language": "pt"})

    assert response.status_code == 422
    assert response.json() == {
        "code": "text_too_short",
        "message": ERROR_MESSAGES[ErrorCode.TEXT_TOO_SHORT],
    }
    assert "50" in response.json()["message"]
    assert MARKER not in response.text


def test_idioma_invalido_devolve_invalid_request_sem_vazar_outros_campos() -> None:
    response = _client().post(
        "/test/analyses", json={"text": JOB_TEXT, "language": "es", "extra": MARKER}
    )

    assert response.status_code == 422
    assert response.json() == {
        "code": "invalid_request",
        "message": ERROR_MESSAGES[ErrorCode.INVALID_REQUEST],
    }
    assert MARKER not in response.text


def test_texto_vazio_com_marcador_em_outro_campo_nao_vaza() -> None:
    response = _client().post(
        "/test/analyses", json={"text": "", "language": "pt", "outro": MARKER}
    )

    assert response.status_code == 422
    assert MARKER not in response.text


def test_texto_com_emoji_cortado_ao_meio_devolve_invalid_request() -> None:
    # O `json=` do cliente não aceita metade de emoji, então o corpo vai pronto.
    body = f'{{"text": "{JOB_TEXT} \\ud83d", "language": "pt"}}'

    response = _client().post(
        "/test/analyses", content=body, headers={"Content-Type": "application/json"}
    )

    assert response.status_code == 422
    assert response.json()["code"] == "invalid_request"
    assert MARKER not in response.text
