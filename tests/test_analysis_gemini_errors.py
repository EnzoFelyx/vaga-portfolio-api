import asyncio
import logging

import httpx2
import pytest

from app.errors.exceptions import (
    DailyQuotaExhaustedError,
    InvalidModelResponseError,
    ModelTimeoutError,
    ModelUnavailableError,
)
from app.errors.messages import ErrorCode
from tests.gemini_fakes import (
    PROVIDER_MARKER,
    SAMPLE_REQUEST,
    call,
    error_response,
    reply_body,
    respond_with,
    text_part,
)
from tests.settings import FAKE_API_KEY

DAILY_QUOTA = "GenerateRequestsPerDayPerProjectPerModel-FreeTier"
MINUTE_QUOTA = "GenerateRequestsPerMinutePerProjectPerModel-FreeTier"
VACANCY_TEXT = "Vaga de teste."


@pytest.fixture(autouse=True)
def _no_real_wait(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr("app.analysis.gemini_client.DEFAULT_RETRY_DELAY_SECONDS", 0.0)


def _assert_nothing_leaked(error: BaseException, caplog: pytest.LogCaptureFixture) -> None:
    for secret in (PROVIDER_MARKER, FAKE_API_KEY, VACANCY_TEXT):
        assert secret not in str(error)
        assert secret not in repr(error)
        assert secret not in caplog.text
    assert error.__cause__ is None
    assert error.__context__ is None


@pytest.mark.parametrize("status", [400, 401, 403])
def test_falha_do_provedor_sem_nova_tentativa_vira_indisponivel_sem_vazar(
    status: int, caplog: pytest.LogCaptureFixture
) -> None:
    caplog.set_level(logging.DEBUG)
    calls: list[int] = []

    async def handler(request: httpx2.Request) -> httpx2.Response:
        calls.append(1)
        return error_response(status)

    with pytest.raises(ModelUnavailableError) as info:
        call(handler)

    assert len(calls) == 1
    _assert_nothing_leaked(info.value, caplog)


@pytest.mark.parametrize("status", [408, 504])
def test_demora_do_provedor_vira_tempo_esgotado_sem_vazar(
    status: int, caplog: pytest.LogCaptureFixture
) -> None:
    caplog.set_level(logging.DEBUG)
    calls: list[int] = []

    async def handler(request: httpx2.Request) -> httpx2.Response:
        calls.append(1)
        return error_response(status)

    with pytest.raises(ModelTimeoutError) as info:
        call(handler)

    assert len(calls) == 1
    _assert_nothing_leaked(info.value, caplog)


def test_erro_de_conexao_vira_modelo_indisponivel_sem_vazar(
    caplog: pytest.LogCaptureFixture,
) -> None:
    caplog.set_level(logging.DEBUG)

    async def handler(request: httpx2.Request) -> httpx2.Response:
        raise httpx2.ConnectError("conexão recusada")

    with pytest.raises(ModelUnavailableError) as info:
        call(handler)

    _assert_nothing_leaked(info.value, caplog)


@pytest.mark.parametrize("status", [500, 502, 503])
def test_erro_5xx_tenta_de_novo_e_aproveita_a_segunda_resposta(status: int) -> None:
    calls: list[int] = []

    async def handler(request: httpx2.Request) -> httpx2.Response:
        calls.append(1)
        if len(calls) == 1:
            return error_response(status)
        return httpx2.Response(200, json=reply_body([text_part("{}")]))

    assert call(handler).text == "{}"
    assert len(calls) == 2


@pytest.mark.parametrize("status", [500, 502, 503])
def test_erro_5xx_esgotado_vira_indisponivel_apos_cinco_tentativas(
    status: int, caplog: pytest.LogCaptureFixture
) -> None:
    caplog.set_level(logging.DEBUG)
    calls: list[int] = []

    async def handler(request: httpx2.Request) -> httpx2.Response:
        calls.append(1)
        return error_response(status)

    with pytest.raises(ModelUnavailableError) as info:
        call(handler)

    assert len(calls) == 5
    _assert_nothing_leaked(info.value, caplog)


def test_429_por_minuto_tenta_de_novo_e_funciona_na_segunda() -> None:
    calls: list[int] = []

    async def handler(request: httpx2.Request) -> httpx2.Response:
        calls.append(1)
        if len(calls) == 1:
            return error_response(429, quota_id=MINUTE_QUOTA, retry_delay="0s")
        return httpx2.Response(200, json=reply_body([text_part('{"ok": true}')]))

    assert call(handler).text == '{"ok": true}'
    assert len(calls) == 2


def test_429_sem_detalhes_tenta_de_novo_com_a_espera_padrao() -> None:
    calls: list[int] = []

    async def handler(request: httpx2.Request) -> httpx2.Response:
        calls.append(1)
        if len(calls) == 1:
            return error_response(429)
        return httpx2.Response(200, json=reply_body([text_part("{}")]))

    call(handler)

    assert len(calls) == 2


def test_429_por_minuto_esgotado_vira_indisponivel_apos_cinco_tentativas(
    caplog: pytest.LogCaptureFixture,
) -> None:
    caplog.set_level(logging.DEBUG)
    calls: list[int] = []

    async def handler(request: httpx2.Request) -> httpx2.Response:
        calls.append(1)
        return error_response(429, quota_id=MINUTE_QUOTA, retry_delay="0s")

    with pytest.raises(ModelUnavailableError) as info:
        call(handler)

    assert len(calls) == 5
    _assert_nothing_leaked(info.value, caplog)


def test_429_por_dia_nao_tenta_de_novo(caplog: pytest.LogCaptureFixture) -> None:
    caplog.set_level(logging.DEBUG)
    calls: list[int] = []

    async def handler(request: httpx2.Request) -> httpx2.Response:
        calls.append(1)
        return error_response(429, quota_id=DAILY_QUOTA, retry_delay="0s")

    with pytest.raises(DailyQuotaExhaustedError) as info:
        call(handler)

    assert len(calls) == 1
    _assert_nothing_leaked(info.value, caplog)


def test_429_por_dia_e_um_modelo_indisponivel_com_o_codigo_do_teto_do_dia() -> None:
    assert issubclass(DailyQuotaExhaustedError, ModelUnavailableError)
    assert DailyQuotaExhaustedError("x").status_code == ModelUnavailableError("x").status_code
    assert DailyQuotaExhaustedError("x").code == ErrorCode.DAILY_LIMIT_REACHED


def test_429_por_minuto_esgotado_nao_e_cota_do_dia() -> None:
    async def handler(request: httpx2.Request) -> httpx2.Response:
        return error_response(429, quota_id=MINUTE_QUOTA, retry_delay="0s")

    with pytest.raises(ModelUnavailableError) as info:
        call(handler)

    assert not isinstance(info.value, DailyQuotaExhaustedError)


def test_429_sem_detalhes_esgotado_nao_e_cota_do_dia() -> None:
    async def handler(request: httpx2.Request) -> httpx2.Response:
        return error_response(429)

    with pytest.raises(ModelUnavailableError) as info:
        call(handler)

    assert not isinstance(info.value, DailyQuotaExhaustedError)


def test_429_com_espera_acima_do_teto_nao_tenta_de_novo(
    caplog: pytest.LogCaptureFixture,
) -> None:
    caplog.set_level(logging.DEBUG)
    calls: list[int] = []

    async def handler(request: httpx2.Request) -> httpx2.Response:
        calls.append(1)
        return error_response(429, quota_id=MINUTE_QUOTA, retry_delay="45s")

    with pytest.raises(ModelUnavailableError) as info:
        call(handler)

    assert len(calls) == 1
    _assert_nothing_leaked(info.value, caplog)


def test_log_das_novas_tentativas_nao_vaza(caplog: pytest.LogCaptureFixture) -> None:
    caplog.set_level(logging.DEBUG)

    async def handler(request: httpx2.Request) -> httpx2.Response:
        return error_response(503)

    with pytest.raises(ModelUnavailableError):
        call(handler)

    assert "503" in caplog.text
    for secret in (PROVIDER_MARKER, FAKE_API_KEY, VACANCY_TEXT, SAMPLE_REQUEST.catalog):
        assert secret not in caplog.text


def test_transporte_mais_lento_que_o_limite_vira_tempo_esgotado(
    caplog: pytest.LogCaptureFixture,
) -> None:
    caplog.set_level(logging.DEBUG)

    async def handler(request: httpx2.Request) -> httpx2.Response:
        await asyncio.sleep(5)
        return error_response(200)

    with pytest.raises(ModelTimeoutError) as info:
        call(handler, timeout_seconds=0.2)

    _assert_nothing_leaked(info.value, caplog)


def test_espera_padrao_dobra_a_cada_tentativa(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr("app.analysis.gemini_client.DEFAULT_RETRY_DELAY_SECONDS", 2.0)
    waits: list[float] = []

    async def fake_sleep(delay: float) -> None:
        waits.append(delay)

    monkeypatch.setattr("app.analysis.gemini_client.asyncio.sleep", fake_sleep)

    async def handler(request: httpx2.Request) -> httpx2.Response:
        return error_response(503)

    with pytest.raises(ModelUnavailableError):
        call(handler)

    assert waits == [2.0, 4.0, 8.0, 16.0]


def test_limite_total_conta_a_espera_entre_tentativas(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr("app.analysis.gemini_client.DEFAULT_RETRY_DELAY_SECONDS", 5.0)
    calls: list[int] = []

    async def handler(request: httpx2.Request) -> httpx2.Response:
        calls.append(1)
        return error_response(503)

    with pytest.raises(ModelTimeoutError):
        call(handler, timeout_seconds=0.3)

    assert len(calls) == 1


@pytest.mark.parametrize(
    "response",
    [
        httpx2.Response(200, text=PROVIDER_MARKER),
        httpx2.Response(200, content=b"\xff\xfe" + PROVIDER_MARKER.encode()),
        httpx2.Response(200, text=f"<html>{PROVIDER_MARKER}</html>"),
    ],
    ids=["texto puro", "bytes inválidos", "html"],
)
def test_corpo_200_que_nao_e_json_vira_resposta_invalida_sem_vazar(
    response: httpx2.Response, caplog: pytest.LogCaptureFixture
) -> None:
    caplog.set_level(logging.DEBUG)

    with pytest.raises(InvalidModelResponseError) as info:
        call(respond_with(response))

    _assert_nothing_leaked(info.value, caplog)
