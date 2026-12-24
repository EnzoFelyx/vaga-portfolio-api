from datetime import UTC, datetime
from pathlib import Path

from fastapi import FastAPI
from fastapi.testclient import TestClient
from pydantic import SecretStr

from app.analysis.model_client import ModelClient, get_model_client
from app.analysis.schemas import AnalysisRequest
from app.captcha.verifier import CaptchaVerifier, get_captcha_verifier
from app.errors.exceptions import CaptchaFailedError
from app.limits import MAX_CAPTCHA_TOKEN_LENGTH
from app.main import create_app
from app.region.policy import COUNTRY_HEADER
from app.usage.service import UsageCounter
from tests.endpoint_support import (
    EXCERPT_A,
    JOB_TEXT,
    make_client,
    raw_response,
    requirement,
)
from tests.fake_model import FakeModelClient
from tests.settings import ALLOWED_ORIGIN, FAKE_HMAC_SECRET, fake_settings
from tests.usage_fakes import FakeUsageStore

NOW = datetime(2026, 12, 24, 12, tzinfo=UTC)
IP_HEADERS = {"x-vercel-forwarded-for": "203.0.113.7", "Origin": ALLOWED_ORIGIN}
CODE = "codigo-secreto-do-visitante"
CAPTCHA_FAILED = {
    "code": "captcha_failed",
    "message": "Não consegui confirmar que você é uma pessoa. Recarregue a página e tente de novo.",
}


class FakeCaptchaVerifier:
    """Implementa o Protocol `CaptchaVerifier`: aceita ou recusa e guarda os códigos recebidos."""

    def __init__(self, *, accept: bool) -> None:
        self.accept = accept
        self.tokens: list[SecretStr | None] = []

    async def verify(self, token: SecretStr | None) -> None:
        self.tokens.append(token)
        if not self.accept:
            raise CaptchaFailedError("Código recusado")

    async def aclose(self) -> None:
        return None


def _fake() -> FakeModelClient:
    return FakeModelClient(raw_response(requirement("Python", "meets", "projeto-a", EXCERPT_A)))


def _client(
    tmp_path: Path,
    fake: FakeModelClient,
    store: FakeUsageStore,
    verifier: FakeCaptchaVerifier | None,
) -> TestClient:
    client = make_client(tmp_path, fake)
    assert isinstance(client.app, FastAPI)
    client.app.state.usage_counter = UsageCounter(store, FAKE_HMAC_SECRET, lambda: NOW)
    if verifier is not None:
        as_protocol: CaptchaVerifier = verifier
        client.app.dependency_overrides[get_captcha_verifier] = lambda: as_protocol
    return client


def _post(client: TestClient, token: str | None = CODE, *, text: str = JOB_TEXT) -> int:
    body: dict[str, str] = {"text": text, "language": "pt"}
    if token is not None:
        body["captcha_token"] = token
    return client.post("/analyses", json=body, headers=IP_HEADERS).status_code


def test_captcha_recusado_responde_403_com_cors_sem_contar_nem_chamar_a_ia(
    tmp_path: Path,
) -> None:
    store = FakeUsageStore()
    fake = _fake()
    client = _client(tmp_path, fake, store, FakeCaptchaVerifier(accept=False))

    response = client.post(
        "/analyses",
        json={"text": JOB_TEXT, "language": "pt", "captcha_token": CODE},
        headers=IP_HEADERS,
    )

    assert response.status_code == 403
    assert response.json() == CAPTCHA_FAILED
    assert response.headers["access-control-allow-origin"] == ALLOWED_ORIGIN
    assert store.increments == []
    assert store.reads == []
    assert fake.requests == []
    assert CODE not in response.text


def test_captcha_aceito_conta_uma_vez_e_chama_a_ia(tmp_path: Path) -> None:
    store = FakeUsageStore()
    fake = _fake()
    verifier = FakeCaptchaVerifier(accept=True)

    assert _post(_client(tmp_path, fake, store, verifier)) == 200

    assert len(store.increments) == 2
    assert len(fake.requests) == 1
    (token,) = verifier.tokens
    assert token is not None
    assert token.get_secret_value() == CODE


def test_pedido_sem_codigo_chega_ao_verificador_como_ausente(tmp_path: Path) -> None:
    verifier = FakeCaptchaVerifier(accept=False)
    store = FakeUsageStore()
    client = _client(tmp_path, _fake(), store, verifier)

    assert _post(client, token=None) == 403

    assert verifier.tokens == [None]
    assert store.increments == []


def test_captcha_desligado_segue_sem_codigo_e_sem_verificador(tmp_path: Path) -> None:
    store = FakeUsageStore()
    fake = _fake()

    assert _post(_client(tmp_path, fake, store, None), token=None) == 200

    assert len(fake.requests) == 1
    assert len(store.increments) == 2


def test_captcha_desligado_ignora_o_codigo_enviado(tmp_path: Path) -> None:
    fake = _fake()

    assert _post(_client(tmp_path, fake, FakeUsageStore(), None)) == 200

    assert len(fake.requests) == 1


def test_codigo_no_limite_de_tamanho_e_aceito(tmp_path: Path) -> None:
    verifier = FakeCaptchaVerifier(accept=True)
    token = "a" * MAX_CAPTCHA_TOKEN_LENGTH

    assert _post(_client(tmp_path, _fake(), FakeUsageStore(), verifier), token) == 200

    assert len(verifier.tokens) == 1


def test_codigo_de_2049_caracteres_responde_422_sem_chamar_o_verificador(
    tmp_path: Path,
) -> None:
    verifier = FakeCaptchaVerifier(accept=True)
    store = FakeUsageStore()
    client = _client(tmp_path, _fake(), store, verifier)
    token = "a" * (MAX_CAPTCHA_TOKEN_LENGTH + 1)

    response = client.post(
        "/analyses",
        json={"text": JOB_TEXT, "language": "pt", "captcha_token": token},
        headers=IP_HEADERS,
    )

    assert MAX_CAPTCHA_TOKEN_LENGTH == 2048
    assert response.status_code == 422
    assert response.json()["code"] == "invalid_request"
    assert token not in response.text
    assert verifier.tokens == []
    assert store.increments == []


def test_repr_do_pedido_nao_mostra_o_codigo() -> None:
    payload = AnalysisRequest(text=JOB_TEXT, language="pt", captcha_token=SecretStr(CODE))

    assert CODE not in repr(payload)
    assert CODE not in str(payload)


def test_em_producao_o_captcha_ja_vem_ligado_e_sem_codigo_responde_403() -> None:
    """A ligação de verdade do `create_app`; sem código, nada chama a Cloudflare."""
    fake: ModelClient = _fake()
    app = create_app(fake_settings(allow_any_country=False))
    app.dependency_overrides[get_model_client] = lambda: fake

    response = TestClient(app).post(
        "/analyses",
        json={"text": JOB_TEXT, "language": "pt"},
        headers={COUNTRY_HEADER: "BR", **IP_HEADERS},
    )

    assert response.status_code == 403
    assert response.json() == CAPTCHA_FAILED
