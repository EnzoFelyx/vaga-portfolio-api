import asyncio
import json
from collections.abc import Callable, Coroutine

import httpx2
import pytest
from pydantic import SecretStr

from app.usage import store as store_module
from app.usage.store import UpstashUsageStore, UsageStoreError

URL = "https://redis-secreto.example"
TOKEN = "token-secreto-123"  # noqa: S105
KEY = "usage:total:2026-12-24"
EXPIRE_AT = 1_800_000_000

Handler = Callable[[httpx2.Request], httpx2.Response]


def _store(
    handler: Handler | Callable[[httpx2.Request], Coroutine[None, None, httpx2.Response]],
) -> UpstashUsageStore:
    client = httpx2.AsyncClient(transport=httpx2.MockTransport(handler))
    return UpstashUsageStore(URL, SecretStr(TOKEN), client)


def _reply(status: int = 200, payload: object = None, content: bytes | None = None) -> Handler:
    def handler(_: httpx2.Request) -> httpx2.Response:
        if content is not None:
            return httpx2.Response(status, content=content)
        return httpx2.Response(status, json=payload)

    return handler


def _increment(store: UpstashUsageStore) -> int:
    return asyncio.run(store.increment(KEY, EXPIRE_AT))


def _read(store: UpstashUsageStore) -> int:
    return asyncio.run(store.read(KEY))


def test_incrementar_envia_a_transacao_com_token_e_devolve_o_valor() -> None:
    seen: list[httpx2.Request] = []

    def handler(request: httpx2.Request) -> httpx2.Response:
        seen.append(request)
        return httpx2.Response(200, json=[{"result": 1}, {"result": 1}])

    assert _increment(_store(handler)) == 1

    (request,) = seen
    assert request.method == "POST"
    assert str(request.url) == f"{URL}/multi-exec"
    assert request.headers["Authorization"] == f"Bearer {TOKEN}"
    assert json.loads(request.content) == [["INCR", KEY], ["EXPIREAT", KEY, EXPIRE_AT]]


def test_incrementar_devolve_o_contador_quando_ja_passou_de_um() -> None:
    assert _increment(_store(_reply(payload=[{"result": 7}, {"result": 1}]))) == 7


def test_url_com_barra_final_nao_duplica_a_barra() -> None:
    seen: list[str] = []

    def handler(request: httpx2.Request) -> httpx2.Response:
        seen.append(str(request.url))
        return httpx2.Response(200, json={"result": "5"})

    client = httpx2.AsyncClient(transport=httpx2.MockTransport(handler))
    asyncio.run(UpstashUsageStore(f"{URL}/", SecretStr(TOKEN), client).read(KEY))

    assert seen == [URL]


def test_ler_envia_get_e_converte_o_texto_em_inteiro() -> None:
    seen: list[httpx2.Request] = []

    def handler(request: httpx2.Request) -> httpx2.Response:
        seen.append(request)
        return httpx2.Response(200, json={"result": "5"})

    assert _read(_store(handler)) == 5

    (request,) = seen
    assert request.method == "POST"
    assert str(request.url) == URL
    assert request.headers["Authorization"] == f"Bearer {TOKEN}"
    assert json.loads(request.content) == ["GET", KEY]


def test_ler_chave_inexistente_vale_zero() -> None:
    assert _read(_store(_reply(payload={"result": None}))) == 0


def test_ler_aceita_resultado_inteiro() -> None:
    assert _read(_store(_reply(payload={"result": 9}))) == 9


@pytest.mark.parametrize(
    ("label", "handler"),
    [
        ("http 500", _reply(500, {"result": 1})),
        ("http 401", _reply(401, {"error": "Unauthorized"})),
        ("http 200 com erro", _reply(200, {"error": "ERR algo"})),
        ("json inválido", _reply(200, content=b"<html>nao e json")),
        ("corpo vazio", _reply(200, content=b"")),
        ("lista de tamanho errado", _reply(200, [{"result": 1}])),
        ("lista grande demais", _reply(200, [{"result": 1}] * 3)),
        ("não é lista", _reply(200, {"result": 1})),
        ("item com erro", _reply(200, [{"error": "WRONGTYPE"}, {"result": 1}])),
        ("segundo item com erro", _reply(200, [{"result": 1}, {"error": "ERR"}])),
        ("item sem result", _reply(200, [{}, {"result": 1}])),
        ("item que não é objeto", _reply(200, [1, 1])),
        ("resultado texto", _reply(200, [{"result": "abc"}, {"result": 1}])),
        ("resultado bool", _reply(200, [{"result": True}, {"result": 1}])),
        ("resultado nulo", _reply(200, [{"result": None}, {"result": 1}])),
        ("resultado decimal", _reply(200, [{"result": 1.5}, {"result": 1}])),
    ],
)
def test_incrementar_com_resposta_ruim_levanta_erro_do_armazenamento(
    label: str, handler: Handler
) -> None:
    with pytest.raises(UsageStoreError):
        _increment(_store(handler))


@pytest.mark.parametrize(
    ("label", "handler"),
    [
        ("http 503", _reply(503, {"result": "1"})),
        ("http 200 com erro", _reply(200, {"error": "ERR"})),
        ("json inválido", _reply(200, content=b"{")),
        ("sem result", _reply(200, {})),
        ("lista", _reply(200, [{"result": 1}])),
        ("resultado bool", _reply(200, {"result": True})),
        ("resultado texto", _reply(200, {"result": "abc"})),
        ("resultado negativo em texto", _reply(200, {"result": "-1"})),
        ("resultado objeto", _reply(200, {"result": {"a": 1}})),
    ],
)
def test_ler_com_resposta_ruim_levanta_erro_do_armazenamento(label: str, handler: Handler) -> None:
    with pytest.raises(UsageStoreError):
        _read(_store(handler))


def test_erro_de_transporte_vira_erro_do_armazenamento() -> None:
    def handler(request: httpx2.Request) -> httpx2.Response:
        raise httpx2.ConnectError(f"falhou ao conectar em {request.url}")

    with pytest.raises(UsageStoreError):
        _increment(_store(handler))
    with pytest.raises(UsageStoreError):
        _read(_store(handler))


def test_estouro_do_tempo_limite_vira_erro_do_armazenamento(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(store_module, "STORE_TIMEOUT_SECONDS", 0.05)

    async def slow(_: httpx2.Request) -> httpx2.Response:
        await asyncio.sleep(2)
        return httpx2.Response(200, json=[{"result": 1}, {"result": 1}])

    with pytest.raises(UsageStoreError):
        _increment(_store(slow))
    with pytest.raises(UsageStoreError):
        _read(_store(slow))


def test_o_limite_de_tempo_padrao_e_de_um_segundo() -> None:
    assert store_module.STORE_TIMEOUT_SECONDS == 1.0


@pytest.mark.parametrize(
    "handler",
    [
        _reply(500, {"error": f"{URL} {TOKEN}"}),
        _reply(200, content=f"{URL} {TOKEN}".encode()),
        _reply(200, [{"error": f"{URL} {TOKEN}"}, {"result": 1}]),
    ],
)
def test_mensagem_do_erro_nao_vaza_url_nem_token(handler: Handler) -> None:
    def failing(request: httpx2.Request) -> httpx2.Response:
        raise httpx2.ConnectError(f"{request.url} {TOKEN}")

    for current in (handler, failing):
        with pytest.raises(UsageStoreError) as error:
            _increment(_store(current))
        text = f"{error.value} {error.value!r} {error.value.__cause__!r}"
        assert TOKEN not in text
        assert "redis-secreto" not in text


def test_erro_do_armazenamento_nao_expoe_a_causa_original() -> None:
    def handler(_: httpx2.Request) -> httpx2.Response:
        raise httpx2.ConnectError("falhou")

    with pytest.raises(UsageStoreError) as error:
        _read(_store(handler))

    assert error.value.__cause__ is None
    assert error.value.__context__ is None
