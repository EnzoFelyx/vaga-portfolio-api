import asyncio
import json
from collections.abc import Iterable

import pytest
from fastapi import FastAPI, Request
from fastapi.testclient import TestClient
from starlette.types import Message, Receive, Scope, Send

from app import body_limit
from app.body_limit import BodySizeLimitMiddleware
from app.errors.messages import ERROR_MESSAGES, ErrorCode
from app.limits import MAX_BODY_BYTES

LIMIT = 10
EXPECTED_BODY = {
    "code": "body_too_large",
    "message": ERROR_MESSAGES[ErrorCode.BODY_TOO_LARGE],
}


class Inner:
    """App interna que lê o corpo todo e guarda o que viu."""

    def __init__(self) -> None:
        self.called = False
        self.body = b""
        self.after_body: Message | None = None

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        self.called = True
        while True:
            message = await receive()
            self.body += message.get("body", b"")
            if not message.get("more_body", False):
                break
        self.after_body = await receive()
        await send({"type": "http.response.start", "status": 204, "headers": []})
        await send({"type": "http.response.body", "body": b""})


def _scope(headers: Iterable[tuple[bytes, bytes]] = (), kind: str = "http") -> Scope:
    return {"type": kind, "method": "POST", "path": "/", "headers": list(headers)}


def _run(
    inner: Inner, scope: Scope, chunks: list[bytes], *, max_bytes: int = LIMIT
) -> tuple[list[Message], list[str]]:
    sent: list[Message] = []
    receive_calls: list[str] = []
    pending = list(chunks)

    async def receive() -> Message:
        if pending:
            body = pending.pop(0)
            receive_calls.append("body")
            return {"type": "http.request", "body": body, "more_body": bool(pending)}
        receive_calls.append("disconnect")
        return {"type": "http.disconnect"}

    async def send(message: Message) -> None:
        sent.append(message)

    asyncio.run(BodySizeLimitMiddleware(inner, max_bytes)(scope, receive, send))
    return sent, receive_calls


def _status(sent: list[Message]) -> int:
    return int(sent[0]["status"])


def _json(sent: list[Message]) -> object:
    return json.loads(b"".join(m.get("body", b"") for m in sent[1:]))


def _length(value: int) -> list[tuple[bytes, bytes]]:
    return [(b"content-length", str(value).encode())]


def test_content_length_acima_do_limite_responde_413_e_descarta_o_corpo() -> None:
    inner = Inner()

    sent, receive_calls = _run(inner, _scope(_length(LIMIT + 1)), [b"x" * (LIMIT + 1)])

    assert _status(sent) == 413
    assert _json(sent) == EXPECTED_BODY
    assert inner.called is False
    assert receive_calls == ["body"]


def test_descarte_do_corpo_recusado_tem_teto() -> None:
    inner = Inner()

    sent, receive_calls = _run(inner, _scope(_length(10_000)), [b"x" * 5] * 100)

    assert _status(sent) == 413
    assert receive_calls == ["body"] * 2


def test_cliente_que_anuncia_e_nao_envia_recebe_413_no_tempo_limite(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(body_limit, "DRAIN_TIMEOUT_SECONDS", 0.05)
    sent: list[Message] = []

    async def receive() -> Message:
        await asyncio.sleep(5)
        return {"type": "http.disconnect"}

    async def send(message: Message) -> None:
        sent.append(message)

    asyncio.run(BodySizeLimitMiddleware(Inner(), LIMIT)(_scope(_length(99)), receive, send))

    assert _status(sent) == 413


def test_corpo_exatamente_no_limite_passa_inteiro() -> None:
    inner = Inner()

    sent, _ = _run(inner, _scope(_length(LIMIT)), [b"x" * LIMIT])

    assert _status(sent) == 204
    assert inner.body == b"x" * LIMIT


def test_corpo_em_pedacos_acima_do_limite_sem_content_length_responde_413() -> None:
    inner = Inner()

    sent, _ = _run(inner, _scope(), [b"x" * 4, b"y" * 4, b"z" * 4])

    assert _status(sent) == 413
    assert _json(sent) == EXPECTED_BODY
    assert inner.called is False


def test_content_length_menor_que_o_real_responde_413() -> None:
    inner = Inner()

    sent, _ = _run(inner, _scope(_length(3)), [b"x" * (LIMIT + 5)])

    assert _status(sent) == 413
    assert inner.called is False


def test_corpo_em_pedacos_no_limite_chega_na_ordem_e_depois_vem_a_desconexao() -> None:
    inner = Inner()

    sent, receive_calls = _run(inner, _scope(), [b"abc", b"def", b"ghij"])

    assert _status(sent) == 204
    assert inner.body == b"abcdefghij"
    assert inner.after_body == {"type": "http.disconnect"}
    assert receive_calls[-1] == "disconnect"


def test_corpo_vazio_passa() -> None:
    inner = Inner()

    sent, _ = _run(inner, _scope(), [b""])

    assert _status(sent) == 204
    assert inner.body == b""


def test_content_length_invalido_nao_derruba_e_vale_a_contagem_real() -> None:
    inner = Inner()

    sent, _ = _run(inner, _scope([(b"content-length", b"abc")]), [b"ok"])

    assert _status(sent) == 204
    assert inner.body == b"ok"


def test_desconexao_antes_do_corpo_nao_levanta_excecao() -> None:
    inner = Inner()

    sent, _ = _run(inner, _scope(), [])

    assert _status(sent) == 204
    assert inner.called is True


def test_escopos_que_nao_sao_http_passam_direto() -> None:
    for kind in ("lifespan", "websocket"):
        seen: list[str] = []

        async def inner(scope: Scope, receive: Receive, send: Send, seen: list[str] = seen) -> None:
            seen.append(scope["type"])

        async def receive() -> Message:
            raise AssertionError("não deveria ler")

        async def send(message: Message) -> None:
            raise AssertionError("não deveria enviar")

        asyncio.run(BodySizeLimitMiddleware(inner, LIMIT)(_scope(kind=kind), receive, send))

        assert seen == [kind]


def test_limite_padrao_e_o_da_configuracao() -> None:
    inner = Inner()
    middleware = BodySizeLimitMiddleware(inner)
    sent: list[Message] = []

    async def receive() -> Message:
        return {"type": "http.request", "body": b"", "more_body": False}

    async def send(message: Message) -> None:
        sent.append(message)

    asyncio.run(middleware(_scope(_length(MAX_BODY_BYTES + 1)), receive, send))

    assert _status(sent) == 413


def _client(max_bytes: int = LIMIT) -> TestClient:
    app = FastAPI()
    app.add_middleware(BodySizeLimitMiddleware, max_bytes=max_bytes)

    @app.post("/eco")
    async def echo(request: Request) -> dict[str, int]:
        return {"size": len(await request.body())}

    return TestClient(app)


def test_rota_recebe_o_corpo_no_limite() -> None:
    response = _client().post("/eco", content=b"x" * LIMIT)

    assert response.status_code == 200
    assert response.json() == {"size": LIMIT}


def test_rota_nao_e_chamada_com_corpo_acima_do_limite() -> None:
    response = _client().post("/eco", content=b"x" * (LIMIT + 1))

    assert response.status_code == 413
    assert response.json() == EXPECTED_BODY


def test_rota_recusa_corpo_em_pedacos_sem_content_length() -> None:
    def chunks() -> Iterable[bytes]:
        yield b"x" * 6
        yield b"y" * 6

    response = _client().post("/eco", content=chunks())

    assert response.status_code == 413
    assert response.json() == EXPECTED_BODY
