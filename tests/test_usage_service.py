import asyncio
import logging
from datetime import UTC, datetime

import pytest

from app.errors.exceptions import DailyLimitReachedError, VisitorLimitError
from app.limits import DAILY_LIMIT, VISITOR_DAILY_LIMIT
from app.usage.day import usage_day
from app.usage.service import UsageCounter
from app.usage.visitor import total_key, visitor_key
from tests.usage_fakes import FakeUsageStore, failing_store

SECRET = "segredo-de-mentira-do-contador"  # noqa: S105
IP = "203.0.113.7"
HEADERS = {"x-vercel-forwarded-for": IP}
NOW = datetime(2026, 12, 24, 12, tzinfo=UTC)
DAY = usage_day(NOW)
VISITOR_KEY = visitor_key(SECRET, DAY, IP)
TOTAL_KEY = total_key(DAY)


class Clock:
    def __init__(self) -> None:
        self.calls = 0

    def __call__(self) -> datetime:
        self.calls += 1
        return NOW


def _counter(store: FakeUsageStore, clock: Clock | None = None) -> UsageCounter:
    return UsageCounter(store, SECRET, clock if clock is not None else Clock())


def _count(counter: UsageCounter) -> None:
    asyncio.run(counter.count(HEADERS))


def test_primeira_analise_conta_o_visitante_e_o_total() -> None:
    store = FakeUsageStore()

    _count(_counter(store))

    assert store.increments == [(VISITOR_KEY, DAY.expires_at), (TOTAL_KEY, DAY.expires_at)]
    assert store.values == {VISITOR_KEY: 1, TOTAL_KEY: 1}


def test_visitante_no_limite_ainda_passa() -> None:
    store = FakeUsageStore({VISITOR_KEY: VISITOR_DAILY_LIMIT - 1})

    _count(_counter(store))

    assert store.values[VISITOR_KEY] == VISITOR_DAILY_LIMIT


def test_visitante_acima_do_limite_levanta_e_nao_conta_o_total() -> None:
    store = FakeUsageStore({VISITOR_KEY: VISITOR_DAILY_LIMIT})

    with pytest.raises(VisitorLimitError):
        _count(_counter(store))

    assert [key for key, _ in store.increments] == [VISITOR_KEY]
    assert TOTAL_KEY not in store.values


def test_total_no_teto_ainda_passa() -> None:
    store = FakeUsageStore({TOTAL_KEY: DAILY_LIMIT - 1})

    _count(_counter(store))

    assert store.values[TOTAL_KEY] == DAILY_LIMIT


def test_total_acima_do_teto_levanta() -> None:
    store = FakeUsageStore({TOTAL_KEY: DAILY_LIMIT})

    with pytest.raises(DailyLimitReachedError):
        _count(_counter(store))

    assert [key for key, _ in store.increments] == [VISITOR_KEY, TOTAL_KEY]


def test_visitantes_diferentes_tem_contagens_separadas() -> None:
    store = FakeUsageStore({VISITOR_KEY: VISITOR_DAILY_LIMIT})
    counter = _counter(store)

    asyncio.run(counter.count({"x-vercel-forwarded-for": "198.51.100.9"}))

    assert store.values[VISITOR_KEY] == VISITOR_DAILY_LIMIT


def test_o_relogio_e_lido_uma_vez_por_contagem() -> None:
    clock = Clock()

    _count(_counter(FakeUsageStore(), clock))

    assert clock.calls == 1


def test_falha_no_armazenamento_nao_levanta_e_registra_so_o_tipo_do_erro(
    caplog: pytest.LogCaptureFixture,
) -> None:
    caplog.set_level(logging.WARNING)

    _count(_counter(failing_store()))

    (record,) = caplog.records
    assert record.levelno == logging.WARNING
    assert "UsageStoreError" in record.getMessage()
    assert IP not in caplog.text
    assert SECRET not in caplog.text
    assert "Falha ao falar" not in caplog.text


def test_erro_inesperado_do_armazenamento_tambem_nao_levanta(
    caplog: pytest.LogCaptureFixture,
) -> None:
    caplog.set_level(logging.WARNING)
    store = FakeUsageStore(increment_error=RuntimeError(f"segredo {SECRET} ip {IP}"))

    _count(_counter(store))

    assert "RuntimeError" in caplog.text
    assert SECRET not in caplog.text
    assert IP not in caplog.text


def test_falha_na_segunda_transacao_nao_levanta() -> None:
    class SecondFails(FakeUsageStore):
        async def increment(self, key: str, expire_at: int) -> int:
            if key == TOTAL_KEY:
                raise RuntimeError("falhou")
            return await super().increment(key, expire_at)

    _count(_counter(SecondFails()))


def test_teto_do_dia_nao_atingido_com_total_vazio() -> None:
    store = FakeUsageStore()

    assert asyncio.run(_counter(store).daily_limit_reached()) is False
    assert store.reads == [TOTAL_KEY]
    assert store.increments == []


def test_teto_do_dia_atingido_quando_o_total_chega_ao_limite() -> None:
    store = FakeUsageStore({TOTAL_KEY: DAILY_LIMIT})

    assert asyncio.run(_counter(store).daily_limit_reached()) is True
    assert store.increments == []


def test_teto_do_dia_nao_atingido_um_abaixo_do_limite() -> None:
    store = FakeUsageStore({TOTAL_KEY: DAILY_LIMIT - 1})

    assert asyncio.run(_counter(store).daily_limit_reached()) is False


def test_leitura_que_falha_considera_disponivel_e_avisa(
    caplog: pytest.LogCaptureFixture,
) -> None:
    caplog.set_level(logging.WARNING)

    assert asyncio.run(_counter(failing_store()).daily_limit_reached()) is False

    (record,) = caplog.records
    assert record.levelno == logging.WARNING
    assert "UsageStoreError" in record.getMessage()
    assert SECRET not in caplog.text
