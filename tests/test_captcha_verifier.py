import asyncio
import json
import logging
from collections.abc import Callable, Coroutine

import httpx2
import pytest
from pydantic import SecretStr

from app.captcha import verifier as verifier_module
from app.captcha.verifier import TurnstileVerifier, expected_hostname
from app.errors.exceptions import CaptchaFailedError, ModelUnavailableError

SECRET = "chave-secreta-do-captcha"  # noqa: S105
CODE = "codigo-secreto-do-visitante"
HOSTNAME = "site.example"
URL = "https://cloudflare.example/siteverify"

Handler = Callable[[httpx2.Request], httpx2.Response]


def _verifier(
    handler: Handler | Callable[[httpx2.Request], Coroutine[None, None, httpx2.Response]],
) -> TurnstileVerifier:
    client = httpx2.AsyncClient(transport=httpx2.MockTransport(handler))
    return TurnstileVerifier(SecretStr(SECRET), HOSTNAME, url=URL, client=client)


def _reply(status: int = 200, payload: object = None, content: bytes | None = None) -> Handler:
    def handler(_: httpx2.Request) -> httpx2.Response:
        if content is not None:
            return httpx2.Response(status, content=content)
        return httpx2.Response(status, json=payload)

    return handler


def _success(hostname: str = HOSTNAME) -> dict[str, object]:
    return {"success": True, "hostname": hostname, "error-codes": []}


def _failure(*codes: str) -> dict[str, object]:
    return {"success": False, "error-codes": list(codes)}


def _verify(verifier: TurnstileVerifier, token: str | None = CODE) -> None:
    secret = None if token is None else SecretStr(token)
    asyncio.run(verifier.verify(secret))


def _own_records(caplog: pytest.LogCaptureFixture) -> list[logging.LogRecord]:
    """Só os registros do verificador (o cliente HTTP também loga a chamada, em INFO)."""
    return [record for record in caplog.records if record.name == verifier_module.logger.name]


def _assert_clean(caplog: pytest.LogCaptureFixture) -> None:
    assert SECRET not in caplog.text
    assert CODE not in caplog.text


def test_codigo_valido_do_site_certo_passa(caplog: pytest.LogCaptureFixture) -> None:
    with caplog.at_level(logging.INFO):
        _verify(_verifier(_reply(payload=_success())))

    assert _own_records(caplog) == []


def test_hostname_e_comparado_sem_diferenciar_maiusculas() -> None:
    _verify(_verifier(_reply(payload=_success("SITE.Example"))))


def test_envia_so_secret_e_response_para_a_cloudflare() -> None:
    seen: list[httpx2.Request] = []

    def handler(request: httpx2.Request) -> httpx2.Response:
        seen.append(request)
        return httpx2.Response(200, json=_success())

    _verify(_verifier(handler))

    (request,) = seen
    assert request.method == "POST"
    assert str(request.url) == URL
    assert json.loads(request.content) == {"secret": SECRET, "response": CODE}


def test_espacos_nas_pontas_do_codigo_saem_antes_do_envio() -> None:
    seen: list[bytes] = []

    def handler(request: httpx2.Request) -> httpx2.Response:
        seen.append(request.content)
        return httpx2.Response(200, json=_success())

    _verify(_verifier(handler), f"  {CODE}\n")

    assert json.loads(seen[0])["response"] == CODE


@pytest.mark.parametrize("token", [None, "", "   ", "\n\t", "código", "x\ud800"])
def test_codigo_ausente_vazio_ou_malformado_recusa_sem_chamar_a_cloudflare(
    token: str | None,
) -> None:
    calls: list[httpx2.Request] = []

    def handler(request: httpx2.Request) -> httpx2.Response:
        calls.append(request)
        return httpx2.Response(200, json=_success())

    with pytest.raises(CaptchaFailedError):
        _verify(_verifier(handler), token)

    assert calls == []


@pytest.mark.parametrize(
    "errors",
    [("timeout-or-duplicate",), ("invalid-input-response",), ("bad-request",), ()],
)
def test_codigo_vencido_repetido_ou_recusado_levanta_captcha_failed(
    errors: tuple[str, ...], caplog: pytest.LogCaptureFixture
) -> None:
    with caplog.at_level(logging.INFO), pytest.raises(CaptchaFailedError) as error:
        _verify(_verifier(_reply(payload=_failure(*errors))))

    assert CODE not in str(error.value)
    assert SECRET not in str(error.value)
    _assert_clean(caplog)


@pytest.mark.parametrize("status", [400, 403, 422])
def test_recusa_com_status_4xx_nao_vira_queda_da_cloudflare(status: int) -> None:
    with pytest.raises(CaptchaFailedError):
        _verify(_verifier(_reply(status, _failure("invalid-input-response"))))


def test_hostname_diferente_levanta_captcha_failed() -> None:
    with pytest.raises(CaptchaFailedError):
        _verify(_verifier(_reply(payload=_success("outro-site.example"))))


def test_sucesso_sem_hostname_conta_como_fora_do_formato(
    caplog: pytest.LogCaptureFixture,
) -> None:
    with caplog.at_level(logging.WARNING):
        _verify(_verifier(_reply(payload={"success": True})))

    assert "invalid_format" in caplog.text


@pytest.mark.parametrize(
    ("handler", "kind"),
    [
        (_reply(500, {"error": "x"}), "http_500"),
        (_reply(502, content=b"<html>erro</html>"), "http_502"),
        (_reply(429, {"error": "devagar"}), "http_429"),
        (_reply(200, content=b"nao e json"), "invalid_format"),
        (_reply(200, payload=["fora", "do", "formato"]), "invalid_format"),
        (_reply(200, payload={"success": "sim", "hostname": HOSTNAME}), "invalid_format"),
        (_reply(200, payload={"sem": "success"}), "invalid_format"),
        (_reply(200, payload=_failure("internal-error")), "internal_error"),
    ],
)
def test_cloudflare_fora_do_ar_nao_levanta_e_loga_so_o_tipo(
    handler: Handler, kind: str, caplog: pytest.LogCaptureFixture
) -> None:
    with caplog.at_level(logging.INFO):
        _verify(_verifier(handler))

    (record,) = _own_records(caplog)
    assert record.levelno == logging.WARNING
    assert record.getMessage() == f"Captcha indisponível, análise segue: {kind}"
    _assert_clean(caplog)


def test_falha_de_rede_nao_levanta_e_loga_network(caplog: pytest.LogCaptureFixture) -> None:
    def handler(request: httpx2.Request) -> httpx2.Response:
        raise httpx2.ConnectError(f"sem rede {SECRET} {CODE}", request=request)

    with caplog.at_level(logging.INFO):
        _verify(_verifier(handler))

    (record,) = _own_records(caplog)
    assert record.levelno == logging.WARNING
    assert record.getMessage().endswith(": network")
    assert record.exc_info is None
    _assert_clean(caplog)


def test_demora_alem_do_limite_nao_levanta_e_loga_timeout(
    monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    monkeypatch.setattr(verifier_module, "VERIFY_TIMEOUT_SECONDS", 0.01)

    async def slow(_: httpx2.Request) -> httpx2.Response:
        await asyncio.sleep(5)
        return httpx2.Response(200, json=_success())

    with caplog.at_level(logging.INFO):
        _verify(_verifier(slow))

    (record,) = _own_records(caplog)
    assert record.getMessage().endswith(": timeout")
    _assert_clean(caplog)


def test_limite_de_tempo_da_chamada_e_de_dois_segundos() -> None:
    assert verifier_module.VERIFY_TIMEOUT_SECONDS == 2.0


@pytest.mark.parametrize("error", ["missing-input-secret", "invalid-input-secret"])
@pytest.mark.parametrize("status", [200, 400, 401, 500])
def test_chave_nossa_recusada_levanta_indisponivel_com_qualquer_status(
    error: str, status: int, caplog: pytest.LogCaptureFixture
) -> None:
    verifier = _verifier(_reply(status, _failure(error)))

    with caplog.at_level(logging.INFO), pytest.raises(ModelUnavailableError) as raised:
        _verify(verifier)

    assert SECRET not in str(raised.value)
    assert CODE not in str(raised.value)
    (record,) = _own_records(caplog)
    assert record.levelno == logging.ERROR
    _assert_clean(caplog)


def test_chave_nossa_recusada_junto_de_outro_erro_ainda_levanta_indisponivel() -> None:
    verifier = _verifier(_reply(200, _failure("invalid-input-response", "invalid-input-secret")))

    with pytest.raises(ModelUnavailableError):
        _verify(verifier)


def test_aclose_fecha_o_cliente() -> None:
    client = httpx2.AsyncClient(transport=httpx2.MockTransport(_reply(payload=_success())))
    verifier = TurnstileVerifier(SecretStr(SECRET), HOSTNAME, url=URL, client=client)

    asyncio.run(verifier.aclose())

    assert client.is_closed


@pytest.mark.parametrize(
    ("origin", "expected"),
    [
        ("https://site.example", "site.example"),
        ("https://Site.Example:8443", "site.example"),
        ("http://localhost:3000", "localhost"),
    ],
)
def test_hostname_esperado_sai_da_origem_permitida(origin: str, expected: str) -> None:
    assert expected_hostname(origin) == expected
