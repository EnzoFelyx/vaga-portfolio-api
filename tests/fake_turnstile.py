"""Cloudflare Turnstile falsa, por HTTP num servidor local em outra thread.

O comportamento sai do código enviado em `response`. Qualquer outro código vale uma vez (a
segunda vez responde `timeout-or-duplicate`, como a Cloudflare).
"""

import json
import threading
from collections.abc import Iterator
from contextlib import contextmanager
from http.server import BaseHTTPRequestHandler

from tests.fake_redis import FakeHttpServer
from tests.settings import ALLOWED_ORIGIN

SITE_HOSTNAME = ALLOWED_ORIGIN.removeprefix("https://")
OTHER_HOSTNAME = "outro-site.example"

EXPIRED = "codigo-vencido"
REJECTED = "codigo-recusado"
OTHER_SITE = "codigo-de-outro-site"
CLOUDFLARE_DOWN = "cloudflare-fora-do-ar"
RATE_LIMITED = "cloudflare-429"
BAD_FORMAT = "resposta-fora-do-formato"
INTERNAL_ERROR = "erro-interno"
WRONG_SECRET = "chave-errada"  # noqa: S105
MISSING_SECRET = "chave-ausente"  # noqa: S105


def _success(hostname: str) -> tuple[int, object]:
    return 200, {"success": True, "hostname": hostname, "error-codes": []}


def _failure(*codes: str, status: int = 200) -> tuple[int, object]:
    return status, {"success": False, "error-codes": list(codes)}


class FakeTurnstile:
    def __init__(self, secret: str) -> None:
        self.secret = secret
        # Corpo JSON de cada pedido recebido, para provar o que foi (e o que não foi) enviado.
        self.requests: list[dict[str, object]] = []
        self.used: set[str] = set()
        self._lock = threading.Lock()

    def reset(self) -> None:
        with self._lock:
            self.requests.clear()
            self.used.clear()

    def handle(self, body: object) -> tuple[int, object]:
        assert isinstance(body, dict)
        with self._lock:
            self.requests.append(body)
            token = str(body.get("response", ""))
            if body.get("secret") != self.secret:
                return _failure("invalid-input-secret")
            fixed: dict[str, tuple[int, object]] = {
                EXPIRED: _failure("timeout-or-duplicate"),
                REJECTED: _failure("invalid-input-response"),
                OTHER_SITE: _success(OTHER_HOSTNAME),
                CLOUDFLARE_DOWN: (500, {"error": "indisponível"}),
                RATE_LIMITED: (429, {"error": "devagar"}),
                BAD_FORMAT: (200, ["fora", "do", "formato"]),
                INTERNAL_ERROR: _failure("internal-error"),
                WRONG_SECRET: _failure("invalid-input-secret"),
                MISSING_SECRET: _failure("missing-input-secret", status=400),
            }
            if token in fixed:
                return fixed[token]
            if token in self.used:
                return _failure("timeout-or-duplicate")
            self.used.add(token)
            return _success(SITE_HOSTNAME)


def _handler_for(turnstile: FakeTurnstile) -> type[BaseHTTPRequestHandler]:
    class Handler(BaseHTTPRequestHandler):
        def do_POST(self) -> None:
            length = int(self.headers.get("Content-Length", "0"))
            status, payload = turnstile.handle(json.loads(self.rfile.read(length)))
            data = json.dumps(payload).encode()
            self.send_response(status)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        def log_message(self, format: str, *args: object) -> None:
            """Silencioso: o log do teste é só o da API."""

    return Handler


@contextmanager
def run_fake_turnstile(secret: str) -> Iterator[tuple[FakeTurnstile, str]]:
    """Sobe a Cloudflare falsa numa porta livre e entrega o estado e o endereço."""
    turnstile = FakeTurnstile(secret)
    server = FakeHttpServer(("127.0.0.1", 0), _handler_for(turnstile))
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        yield turnstile, f"http://127.0.0.1:{server.server_address[1]}"
    finally:
        server.shutdown()
        server.server_close()
        thread.join()
