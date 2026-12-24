"""Com o uvicorn de verdade: a falha inesperada não deixa a mensagem nem o traceback no log."""

import socket
import subprocess
import sys
import time
from collections.abc import Iterator
from pathlib import Path

import httpx2
import pytest

from tests.failing_app import ALLOWED_ORIGIN, LEAK_ERROR

PROJECT_ROOT = Path(__file__).resolve().parent.parent
STARTUP_TIMEOUT_SECONDS = 15.0
REQUEST_TIMEOUT_SECONDS = 5.0
SHUTDOWN_TIMEOUT_SECONDS = 10.0
POLL_INTERVAL_SECONDS = 0.1


def _free_port() -> int:
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        port: int = sock.getsockname()[1]
        return port


def _wait_until_up(base_url: str, process: subprocess.Popen[bytes]) -> None:
    deadline = time.monotonic() + STARTUP_TIMEOUT_SECONDS
    while time.monotonic() < deadline:
        if process.poll() is not None:
            pytest.fail("O uvicorn terminou antes de ficar pronto.")
        try:
            if httpx2.get(f"{base_url}/health", timeout=REQUEST_TIMEOUT_SECONDS).status_code == 200:
                return
        except httpx2.TransportError:
            time.sleep(POLL_INTERVAL_SECONDS)
    pytest.fail("O uvicorn não ficou pronto a tempo.")


@pytest.fixture
def server(tmp_path: Path) -> Iterator[tuple[str, Path]]:
    port = _free_port()
    log_path = tmp_path / "uvicorn.log"
    with log_path.open("wb") as log_file:
        process = subprocess.Popen(  # noqa: S603
            [
                sys.executable,
                "-m",
                "uvicorn",
                "tests.failing_app:create_failing_app",
                "--factory",
                "--host",
                "127.0.0.1",
                "--port",
                str(port),
            ],
            cwd=PROJECT_ROOT,
            stdout=log_file,
            stderr=subprocess.STDOUT,
        )
        base_url = f"http://127.0.0.1:{port}"
        try:
            _wait_until_up(base_url, process)
            yield base_url, log_path
        finally:
            process.terminate()
            try:
                process.wait(timeout=SHUTDOWN_TIMEOUT_SECONDS)
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait()


def test_falha_inesperada_no_uvicorn_nao_vaza_a_mensagem_nem_o_traceback(
    server: tuple[str, Path],
) -> None:
    base_url, log_path = server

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
