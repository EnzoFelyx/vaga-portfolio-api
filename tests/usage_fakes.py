"""Loja de contagem falsa, em memória, para os testes do contador e da rota."""

from app.usage.store import UsageStoreError


class FakeUsageStore:
    """Implementa o Protocol `UsageStore` sem rede. Guarda os valores e as chamadas."""

    def __init__(
        self,
        values: dict[str, int] | None = None,
        *,
        increment_error: Exception | None = None,
        read_error: Exception | None = None,
    ) -> None:
        self.values: dict[str, int] = dict(values or {})
        self.increment_error = increment_error
        self.read_error = read_error
        self.increments: list[tuple[str, int]] = []
        self.reads: list[str] = []

    async def increment(self, key: str, expire_at: int) -> int:
        self.increments.append((key, expire_at))
        if self.increment_error is not None:
            raise self.increment_error
        self.values[key] = self.values.get(key, 0) + 1
        return self.values[key]

    async def read(self, key: str) -> int:
        self.reads.append(key)
        if self.read_error is not None:
            raise self.read_error
        return self.values.get(key, 0)

    async def aclose(self) -> None:
        return None


def failing_store() -> FakeUsageStore:
    error = UsageStoreError("Falha ao falar com o Redis")
    return FakeUsageStore(increment_error=error, read_error=error)
