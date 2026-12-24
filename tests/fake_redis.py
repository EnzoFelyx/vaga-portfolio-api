"""Redis falso que fala o REST da Upstash por HTTP, num servidor local em outra thread.

Entende só o que a API usa: `INCR`, `EXPIREAT` (em `/multi-exec`) e `GET` (na raiz).
"""

import json
import threading
from collections.abc import Iterator
from contextlib import contextmanager
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

FAKE_ERROR = "ERR falha de teste"


class FakeRedis:
    """Estado do Redis falso. `failure` liga a falha: `http` (500) ou `error200` (erro com 200)."""

    def __init__(self, token: str) -> None:
        self.token = token
        self.failure: str | None = None
        self.values: dict[str, int] = {}
        self.expirations: dict[str, int] = {}
        # Cada pedido recebido: (caminho, cabeçalho Authorization, corpo já lido do JSON).
        self.requests: list[tuple[str, str, object]] = []
        self._lock = threading.Lock()

    def reset(self) -> None:
        """Volta ao estado inicial, para o próximo teste."""
        with self._lock:
            self.failure = None
            self.values.clear()
            self.expirations.clear()
            self.requests.clear()

    def _run(self, command: object) -> dict[str, object]:
        assert isinstance(command, list)
        name, key = command[0], str(command[1])
        if name == "INCR":
            self.values[key] = self.values.get(key, 0) + 1
            return {"result": self.values[key]}
        if name == "EXPIREAT":
            self.expirations[key] = int(command[2])
            return {"result": 1}
        if name == "GET":
            value = self.values.get(key)
            return {"result": None if value is None else str(value)}
        return {"error": FAKE_ERROR}

    def handle(self, path: str, authorization: str, body: object) -> tuple[int, object]:
        with self._lock:
            self.requests.append((path, authorization, body))
            if authorization != f"Bearer {self.token}":
                return 401, {"error": "Unauthorized"}
            if self.failure == "http":
                return 500, {"error": FAKE_ERROR}
            if self.failure == "error200":
                return 200, {"error": FAKE_ERROR}
            if path == "/multi-exec":
                assert isinstance(body, list)
                return 200, [self._run(command) for command in body]
            return 200, self._run(body)

    @property
    def increments(self) -> int:
        """Quantas transações de contagem chegaram (para provar o que NÃO foi contado)."""
        return sum(1 for path, _, _ in self.requests if path == "/multi-exec")


def _handler_for(redis: FakeRedis) -> type[BaseHTTPRequestHandler]:
    class Handler(BaseHTTPRequestHandler):
        def do_POST(self) -> None:
            length = int(self.headers.get("Content-Length", "0"))
            body = json.loads(self.rfile.read(length))
            status, payload = redis.handle(self.path, self.headers.get("Authorization", ""), body)
            data = json.dumps(payload).encode()
            self.send_response(status)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        def log_message(self, format: str, *args: object) -> None:
            """Silencioso: o log do teste é só o da API."""

    return Handler


class FakeHttpServer(ThreadingHTTPServer):
    """Servidor dos serviços falsos (Redis e Cloudflare)."""

    # O padrão (5) recusaria conexões no teste de pedidos simultâneos.
    request_queue_size = 128


@contextmanager
def run_fake_redis(token: str) -> Iterator[tuple[FakeRedis, str]]:
    """Sobe o Redis falso numa porta livre e entrega o estado e o endereço."""
    redis = FakeRedis(token)
    server = FakeHttpServer(("127.0.0.1", 0), _handler_for(redis))
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        yield redis, f"http://127.0.0.1:{server.server_address[1]}"
    finally:
        server.shutdown()
        server.server_close()
        thread.join()
