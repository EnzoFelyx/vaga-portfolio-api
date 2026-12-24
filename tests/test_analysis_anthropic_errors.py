import asyncio
import logging

import httpx2
import pytest

from app.errors.exceptions import ModelTimeoutError, ModelUnavailableError
from tests.anthropic_fakes import PROVIDER_MARKER, call, error_response, respond_with
from tests.settings import FAKE_API_KEY


def _assert_nothing_leaked(error: BaseException, caplog: pytest.LogCaptureFixture) -> None:
    for secret in (PROVIDER_MARKER, FAKE_API_KEY):
        assert secret not in str(error)
        assert secret not in repr(error)
        assert secret not in caplog.text
    assert error.__cause__ is None
    assert error.__context__ is None


@pytest.mark.parametrize("status", [400, 401, 402, 403, 429, 500, 529])
def test_falha_do_provedor_vira_modelo_indisponivel_sem_vazar(
    status: int, caplog: pytest.LogCaptureFixture
) -> None:
    caplog.set_level(logging.DEBUG)

    with pytest.raises(ModelUnavailableError) as info:
        call(respond_with(error_response(status)))

    _assert_nothing_leaked(info.value, caplog)


@pytest.mark.parametrize("status", [408, 504])
def test_demora_do_provedor_vira_tempo_esgotado_sem_vazar(
    status: int, caplog: pytest.LogCaptureFixture
) -> None:
    caplog.set_level(logging.DEBUG)

    with pytest.raises(ModelTimeoutError) as info:
        call(respond_with(error_response(status)))

    _assert_nothing_leaked(info.value, caplog)


def test_saldo_de_credito_baixo_vira_modelo_indisponivel(
    caplog: pytest.LogCaptureFixture,
) -> None:
    caplog.set_level(logging.DEBUG)
    message = f"credit balance too low {PROVIDER_MARKER}"
    body = {"type": "error", "error": {"type": "invalid_request_error", "message": message}}

    with pytest.raises(ModelUnavailableError) as info:
        call(respond_with(httpx2.Response(400, json=body)))

    _assert_nothing_leaked(info.value, caplog)


def test_erro_de_conexao_vira_modelo_indisponivel_sem_vazar(
    caplog: pytest.LogCaptureFixture,
) -> None:
    caplog.set_level(logging.DEBUG)

    async def handler(request: httpx2.Request) -> httpx2.Response:
        # Erro de conexão não tem corpo do provedor; o SDK registra a mensagem dele no DEBUG.
        raise httpx2.ConnectError("conexão recusada")

    with pytest.raises(ModelUnavailableError) as info:
        call(handler)

    _assert_nothing_leaked(info.value, caplog)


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


def test_novas_tentativas_param_no_maximo_e_viram_modelo_indisponivel() -> None:
    calls: list[int] = []

    async def handler(request: httpx2.Request) -> httpx2.Response:
        calls.append(1)
        # `retry-after-ms` pequeno mantém o teste rápido sem mudar a lógica de tentativas.
        return error_response(529, retry_after_ms=1)

    with pytest.raises(ModelUnavailableError):
        call(handler, max_retries=2)

    assert len(calls) == 3


def test_limite_total_conta_as_novas_tentativas() -> None:
    calls: list[int] = []

    async def handler(request: httpx2.Request) -> httpx2.Response:
        calls.append(1)
        return error_response(529)

    # O SDK espera pelo menos ~0,4 s antes da segunda tentativa: o limite de 0,3 s no total
    # estoura nessa espera, antes de as tentativas acabarem.
    with pytest.raises(ModelTimeoutError):
        call(handler, timeout_seconds=0.3, max_retries=5)

    assert len(calls) == 1
