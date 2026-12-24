"""Captcha contra o uvicorn de verdade, com a Cloudflare falsa por HTTP."""

import httpx2
import pytest

from tests.fake_turnstile import (
    BAD_FORMAT,
    CLOUDFLARE_DOWN,
    EXPIRED,
    INTERNAL_ERROR,
    MISSING_SECRET,
    OTHER_SITE,
    RATE_LIMITED,
    REJECTED,
    WRONG_SECRET,
)
from tests.integration.conftest import Service
from tests.settings import ALLOWED_ORIGIN, FAKE_TURNSTILE_KEY

VALID_TEXT = "Vaga de teste com Python e FastAPI, para o captcha. MARCADOR-DA-VAGA-88 " * 2
CAPTCHA_FAILED = {
    "code": "captcha_failed",
    "message": "Não consegui confirmar que você é uma pessoa. Recarregue a página e tente de novo.",
}
FAILED_CODES = [EXPIRED, REJECTED, OTHER_SITE, "", "   "]
OUTAGE_CODES = [CLOUDFLARE_DOWN, RATE_LIMITED, BAD_FORMAT, INTERNAL_ERROR]
WRONG_KEY_CODES = [WRONG_SECRET, MISSING_SECRET]


def _assert_cors(response: httpx2.Response) -> None:
    assert response.headers["access-control-allow-origin"] == ALLOWED_ORIGIN


def _assert_no_secrets(service: Service, response: httpx2.Response, code: str | None) -> None:
    """Nem a chave nem o código do visitante vazam no log ou no corpo da resposta."""
    for text in (service.log(), response.text):
        assert FAKE_TURNSTILE_KEY not in text
        if code and code.strip():
            assert code not in text


def test_codigo_valido_passa_e_conta(service: Service) -> None:
    response = service.post_analysis(VALID_TEXT, ip=service.new_ip())

    assert response.status_code == 200
    _assert_cors(response)
    assert service.redis.increments > 0


def test_codigo_ausente_responde_403_sem_contar(service: Service) -> None:
    response = service.post_with_captcha(VALID_TEXT, ip=service.new_ip(), captcha_token=None)

    assert response.status_code == 403
    assert response.json() == CAPTCHA_FAILED
    _assert_cors(response)
    assert service.redis.increments == 0
    assert service.turnstile.requests == []


@pytest.mark.parametrize("code", FAILED_CODES)
def test_codigo_recusado_responde_403_sem_contar(service: Service, code: str) -> None:
    response = service.post_with_captcha(VALID_TEXT, ip=service.new_ip(), captcha_token=code)

    assert response.status_code == 403
    assert response.json() == CAPTCHA_FAILED
    _assert_cors(response)
    assert service.redis.increments == 0
    _assert_no_secrets(service, response, code)


@pytest.mark.parametrize("code", ["", "   "])
def test_codigo_vazio_nem_chega_a_cloudflare(service: Service, code: str) -> None:
    service.post_with_captcha(VALID_TEXT, ip=service.new_ip(), captcha_token=code)

    assert service.turnstile.requests == []


def test_codigo_repetido_passa_na_primeira_e_responde_403_na_segunda(service: Service) -> None:
    ip = service.new_ip()
    code = service.new_token()

    first = service.post_with_captcha(VALID_TEXT, ip=ip, captcha_token=code)
    counted = service.redis.increments
    second = service.post_with_captcha(VALID_TEXT, ip=ip, captcha_token=code)

    assert first.status_code == 200
    assert counted > 0
    assert second.status_code == 403
    assert second.json() == CAPTCHA_FAILED
    _assert_cors(second)
    assert service.redis.increments == counted
    _assert_no_secrets(service, second, code)


def test_codigo_de_outro_site_nao_conta_nem_passa_a_vez_do_visitante(service: Service) -> None:
    ip = service.new_ip()

    refused = service.post_with_captcha(VALID_TEXT, ip=ip, captcha_token=OTHER_SITE)
    accepted = service.post_analysis(VALID_TEXT, ip=ip)

    assert refused.status_code == 403
    assert accepted.status_code == 200


@pytest.mark.parametrize("code", OUTAGE_CODES)
def test_cloudflare_fora_do_ar_deixa_a_analise_seguir_e_conta(service: Service, code: str) -> None:
    response = service.post_with_captcha(VALID_TEXT, ip=service.new_ip(), captcha_token=code)

    assert response.status_code == 200
    _assert_cors(response)
    assert service.redis.increments > 0
    log = service.log()
    assert "Captcha indisponível" in log
    _assert_no_secrets(service, response, code)


@pytest.mark.parametrize(
    ("code", "kind"),
    [
        (CLOUDFLARE_DOWN, "http_500"),
        (RATE_LIMITED, "http_429"),
        (BAD_FORMAT, "invalid_format"),
        (INTERNAL_ERROR, "internal_error"),
    ],
)
def test_aviso_de_cloudflare_fora_do_ar_leva_so_o_tipo(
    service: Service, code: str, kind: str
) -> None:
    service.post_with_captcha(VALID_TEXT, ip=service.new_ip(), captcha_token=code)

    assert f"Captcha indisponível, análise segue: {kind}" in service.log()


@pytest.mark.parametrize("code", WRONG_KEY_CODES)
def test_chave_nossa_recusada_responde_503_sem_contar(service: Service, code: str) -> None:
    response = service.post_with_captcha(VALID_TEXT, ip=service.new_ip(), captcha_token=code)

    assert response.status_code == 503
    assert response.json()["code"] == "model_unavailable"
    _assert_cors(response)
    assert service.redis.increments == 0
    assert "recusou a chave secreta" in service.log()
    _assert_no_secrets(service, response, code)


def test_so_secret_e_response_vao_para_a_cloudflare(service: Service) -> None:
    code = service.new_token()

    service.post_with_captcha(VALID_TEXT, ip=service.new_ip(), captcha_token=code)

    assert service.turnstile.requests == [{"secret": FAKE_TURNSTILE_KEY, "response": code}]


def test_o_ip_do_visitante_nao_vai_para_a_cloudflare(service: Service) -> None:
    ip = service.new_ip()

    service.post_analysis(VALID_TEXT, ip=ip)

    (body,) = service.turnstile.requests
    assert set(body) == {"secret", "response"}
    assert ip not in str(body)


def test_recusa_do_captcha_nao_gasta_o_limite_do_visitante(service: Service) -> None:
    ip = service.new_ip()

    for _ in range(12):
        refused = service.post_with_captcha(VALID_TEXT, ip=ip, captcha_token=EXPIRED)
        assert refused.status_code == 403

    assert service.post_analysis(VALID_TEXT, ip=ip).status_code == 200
