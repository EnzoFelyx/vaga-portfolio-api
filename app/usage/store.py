"""Armazenamento da contagem: a interface e o cliente REST do Redis da Upstash."""

import asyncio
from typing import Protocol

import httpx2
from pydantic import SecretStr

# Limite de cada chamada ao Redis, no total (conexão, envio e resposta).
STORE_TIMEOUT_SECONDS = 1.0
_INCR_COMMANDS = 2


class UsageStoreError(Exception):
    """Falha ao falar com o Redis. A mensagem é fixa: nunca leva URL, token nem resposta."""


class UsageStore(Protocol):
    async def increment(self, key: str, expire_at: int) -> int:
        """Soma 1 à chave, define quando ela expira (epoch, em segundos) e devolve o novo valor."""
        ...

    async def read(self, key: str) -> int:
        """Lê a chave sem alterá-la; chave que não existe vale 0."""
        ...

    async def aclose(self) -> None: ...


def _result(item: object) -> object:
    if not isinstance(item, dict) or "error" in item or "result" not in item:
        raise UsageStoreError("Resposta inválida do Redis")
    return item["result"]


def _as_int(value: object) -> int:
    # `bool` é `int` em Python, mas nunca é uma contagem.
    if isinstance(value, bool):
        raise UsageStoreError("Resposta inválida do Redis")
    if isinstance(value, int):
        return value
    if isinstance(value, str) and value.isdecimal():
        return int(value)
    raise UsageStoreError("Resposta inválida do Redis")


class UpstashUsageStore:
    """Fala com a API REST da Upstash. Um erro pode vir com HTTP 200, em `{"error": ...}` ou
    dentro de um item da transação; todos viram `UsageStoreError`."""

    def __init__(self, url: str, token: SecretStr, client: httpx2.AsyncClient | None = None):
        self._url = url.rstrip("/")
        self._token = token
        self._client = (
            client if client is not None else httpx2.AsyncClient(timeout=STORE_TIMEOUT_SECONDS)
        )

    async def _post(self, path: str, body: list[object]) -> object:
        headers = {"Authorization": f"Bearer {self._token.get_secret_value()}"}
        try:
            async with asyncio.timeout(STORE_TIMEOUT_SECONDS):
                response = await self._client.post(f"{self._url}{path}", json=body, headers=headers)
                payload: object = response.json()
        except httpx2.HTTPError, httpx2.InvalidURL, ValueError, TimeoutError:
            pass
        else:
            if not response.is_success or (isinstance(payload, dict) and "error" in payload):
                raise UsageStoreError("O Redis recusou o pedido")
            return payload
        # Fora do `except`: a exceção original leva o pedido, com o token e o endereço.
        raise UsageStoreError("Falha ao falar com o Redis")

    async def increment(self, key: str, expire_at: int) -> int:
        payload = await self._post("/multi-exec", [["INCR", key], ["EXPIREAT", key, expire_at]])
        if not isinstance(payload, list) or len(payload) != _INCR_COMMANDS:
            raise UsageStoreError("Resposta inválida do Redis")
        results = [_result(item) for item in payload]
        return _as_int(results[0])

    async def read(self, key: str) -> int:
        payload = await self._post("", ["GET", key])
        value = _result(payload)
        return 0 if value is None else _as_int(value)

    async def aclose(self) -> None:
        await self._client.aclose()
