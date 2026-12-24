"""Com o uvicorn de verdade: o que sai (e o que não sai) no log."""

from pathlib import Path

import httpx2

from tests.failing_app import LEAK_ERROR
from tests.fake_model_app import JOB_TEXT, RAW_RESPONSE
from tests.settings import ALLOWED_ORIGIN
from tests.uvicorn_server import REQUEST_TIMEOUT_SECONDS, run_uvicorn


def test_falha_inesperada_no_uvicorn_nao_vaza_a_mensagem_nem_o_traceback(tmp_path: Path) -> None:
    log_path = tmp_path / "uvicorn.log"

    with run_uvicorn("tests.failing_app:create_failing_app", log_path) as base_url:
        response = httpx2.get(
            f"{base_url}/test/boom",
            headers={"Origin": ALLOWED_ORIGIN},
            timeout=REQUEST_TIMEOUT_SECONDS,
        )

    assert response.status_code == 500
    assert response.json() == {
        "code": "internal_error",
        "message": "Algo deu errado do nosso lado. Tente de novo em instantes.",
    }
    assert response.headers["access-control-allow-origin"] == ALLOWED_ORIGIN
    assert LEAK_ERROR not in response.text

    log = log_path.read_text(encoding="utf-8")
    assert "RuntimeError em GET /test/boom" in log
    assert LEAK_ERROR not in log
    assert "Traceback" not in log


def test_analise_no_uvicorn_grava_uma_linha_de_uso_sem_a_vaga(tmp_path: Path) -> None:
    log_path = tmp_path / "uvicorn.log"

    with run_uvicorn("tests.fake_model_app:create_fake_model_app", log_path) as base_url:
        response = httpx2.post(
            f"{base_url}/analyses",
            json={"text": JOB_TEXT, "language": "pt"},
            timeout=REQUEST_TIMEOUT_SECONDS,
        )

    assert response.status_code == 200
    log = log_path.read_text(encoding="utf-8")
    assert log.count("Chamada ao modelo:") == 1
    assert "entrada=100" in log
    assert JOB_TEXT not in log
    assert RAW_RESPONSE not in log
