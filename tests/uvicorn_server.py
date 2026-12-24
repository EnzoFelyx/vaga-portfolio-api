"""Apoio dos testes com o uvicorn de verdade: sobe a API num processo e grava o log num arquivo."""

import os
import socket
import subprocess
import sys
import time
from collections.abc import Iterator, Mapping
from contextlib import contextmanager
from pathlib import Path

import httpx2
import pytest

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


@contextmanager
def run_uvicorn(
    factory: str, log_path: Path, env: Mapping[str, str] | None = None
) -> Iterator[str]:
    """Sobe `factory` (`módulo:função`) numa porta livre e entrega o endereço. `env` soma
    variáveis ao ambiente do processo."""
    port = _free_port()
    with log_path.open("wb") as log_file:
        process = subprocess.Popen(  # noqa: S603
            [
                sys.executable,
                "-m",
                "uvicorn",
                factory,
                "--factory",
                "--host",
                "127.0.0.1",
                "--port",
                str(port),
            ],
            cwd=PROJECT_ROOT,
            env={**os.environ, **(env or {})},
            stdout=log_file,
            stderr=subprocess.STDOUT,
        )
        base_url = f"http://127.0.0.1:{port}"
        try:
            _wait_until_up(base_url, process)
            yield base_url
        finally:
            process.terminate()
            try:
                process.wait(timeout=SHUTDOWN_TIMEOUT_SECONDS)
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait()
