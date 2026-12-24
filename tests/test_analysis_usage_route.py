from datetime import UTC, datetime
from pathlib import Path

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.config import Settings
from app.errors.exceptions import ModelUnavailableError
from app.limits import DAILY_LIMIT, MAX_BODY_BYTES, VISITOR_DAILY_LIMIT
from app.region.policy import COUNTRY_HEADER
from app.usage.day import usage_day
from app.usage.service import UsageCounter
from app.usage.visitor import total_key
from tests.endpoint_support import (
    EXCERPT_A,
    JOB_TEXT,
    make_client,
    raw_response,
    requirement,
)
from tests.fake_model import FakeModelClient
from tests.settings import FAKE_HMAC_SECRET, fake_settings
from tests.usage_fakes import FakeUsageStore, failing_store

NOW = datetime(2026, 12, 24, 12, tzinfo=UTC)
TOTAL_KEY = total_key(usage_day(NOW))
IP_HEADERS = {"x-vercel-forwarded-for": "203.0.113.7"}
RATE_LIMITED = {
    "code": "rate_limited",
    "message": "Você chegou ao limite de 10 análises por hoje. Tente de novo amanhã.",
}
DAILY_LIMIT_BODY = {
    "code": "daily_limit_reached",
    "message": "As análises de hoje acabaram. Tente de novo amanhã.",
}


def _fake() -> FakeModelClient:
    return FakeModelClient(raw_response(requirement("Python", "meets", "projeto-a", EXCERPT_A)))


def _client(
    tmp_path: Path,
    fake: FakeModelClient,
    store: FakeUsageStore | None,
    *,
    settings: Settings | None = None,
) -> TestClient:
    client = make_client(tmp_path, fake, settings=settings)
    assert isinstance(client.app, FastAPI)
    if store is not None:
        client.app.state.usage_counter = UsageCounter(store, FAKE_HMAC_SECRET, lambda: NOW)
    return client


def _post(
    client: TestClient,
    *,
    text: str = JOB_TEXT,
    language: str = "pt",
    headers: dict[str, str] | None = None,
) -> int:
    response = client.post(
        "/analyses", json={"text": text, "language": language}, headers=headers or IP_HEADERS
    )
    return response.status_code


def _visitor_counts(store: FakeUsageStore) -> int:
    return sum(count for key, count in store.values.items() if key != TOTAL_KEY)


def test_analise_bem_sucedida_conta_uma_vez(tmp_path: Path) -> None:
    store = FakeUsageStore()
    fake = _fake()

    assert _post(_client(tmp_path, fake, store)) == 200

    assert _visitor_counts(store) == 1
    assert store.values[TOTAL_KEY] == 1
    assert len(fake.requests) == 1


def test_falha_do_modelo_tambem_conta(tmp_path: Path) -> None:
    store = FakeUsageStore()
    fake = FakeModelClient(error=ModelUnavailableError())

    assert _post(_client(tmp_path, fake, store)) == 503

    assert _visitor_counts(store) == 1
    assert store.values[TOTAL_KEY] == 1


@pytest.mark.parametrize(
    ("text", "language"),
    [("curto", "pt"), ("a" * 10_001, "pt"), (JOB_TEXT, "xx"), ("", "pt")],
    ids=["texto curto", "texto longo", "idioma inválido", "texto vazio"],
)
def test_pedido_invalido_422_nao_conta(tmp_path: Path, text: str, language: str) -> None:
    store = FakeUsageStore()
    fake = _fake()

    assert _post(_client(tmp_path, fake, store), text=text, language=language) == 422

    assert store.increments == []
    assert fake.requests == []


@pytest.mark.parametrize("country", ["BR", "US"])
def test_pais_bloqueado_403_nao_conta(tmp_path: Path, country: str) -> None:
    store = FakeUsageStore()
    fake = _fake()
    client = _client(tmp_path, fake, store, settings=fake_settings(allow_any_country=False))

    status = _post(client, headers={**IP_HEADERS})
    assert status == 403
    assert store.increments == []

    served = _post(client, headers={**IP_HEADERS, COUNTRY_HEADER: country})
    assert served == 200
    assert _visitor_counts(store) == 1


def test_pais_bloqueado_de_verdade_403_nao_conta(tmp_path: Path) -> None:
    store = FakeUsageStore()
    client = _client(tmp_path, _fake(), store, settings=fake_settings(allow_any_country=False))

    assert _post(client, headers={**IP_HEADERS, COUNTRY_HEADER: "PT"}) == 403

    assert store.increments == []


def test_corpo_grande_413_nao_conta(tmp_path: Path) -> None:
    store = FakeUsageStore()
    fake = _fake()
    client = _client(tmp_path, fake, store)

    response = client.post(
        "/analyses",
        content=b"x" * (MAX_BODY_BYTES + 1),
        headers={**IP_HEADERS, "content-type": "application/json"},
    )

    assert response.status_code == 413
    assert response.json()["code"] == "body_too_large"
    assert store.increments == []
    assert fake.requests == []


def test_visitante_no_decimo_primeiro_pedido_recebe_429_sem_chamar_o_modelo(
    tmp_path: Path,
) -> None:
    store = FakeUsageStore()
    fake = _fake()
    client = _client(tmp_path, fake, store)

    for _ in range(VISITOR_DAILY_LIMIT):
        assert _post(client) == 200
    response = client.post(
        "/analyses", json={"text": JOB_TEXT, "language": "pt"}, headers=IP_HEADERS
    )

    assert response.status_code == 429
    assert response.json() == RATE_LIMITED
    assert len(fake.requests) == VISITOR_DAILY_LIMIT
    assert store.values[TOTAL_KEY] == VISITOR_DAILY_LIMIT


def test_outro_visitante_nao_e_afetado_pelo_limite_de_um(tmp_path: Path) -> None:
    client = _client(tmp_path, _fake(), FakeUsageStore())

    for _ in range(VISITOR_DAILY_LIMIT + 1):
        _post(client)

    assert _post(client, headers={"x-vercel-forwarded-for": "198.51.100.9"}) == 200


def test_teto_do_dia_responde_503_sem_chamar_o_modelo(tmp_path: Path) -> None:
    store = FakeUsageStore({TOTAL_KEY: DAILY_LIMIT})
    fake = _fake()
    client = _client(tmp_path, fake, store)

    response = client.post(
        "/analyses", json={"text": JOB_TEXT, "language": "pt"}, headers=IP_HEADERS
    )

    assert response.status_code == 503
    assert response.json() == DAILY_LIMIT_BODY
    assert fake.requests == []


def test_loja_que_falha_nao_impede_a_analise(tmp_path: Path) -> None:
    fake = _fake()

    assert _post(_client(tmp_path, fake, failing_store())) == 200

    assert len(fake.requests) == 1


def test_sem_contador_a_contagem_fica_desligada_e_a_analise_segue(tmp_path: Path) -> None:
    fake = _fake()

    assert _post(_client(tmp_path, fake, None)) == 200

    assert len(fake.requests) == 1


def test_disponibilidade_sem_uso_registrado_esta_disponivel(tmp_path: Path) -> None:
    store = FakeUsageStore()
    client = _client(tmp_path, _fake(), store)

    response = client.get("/analyses/availability", headers=IP_HEADERS)

    assert response.status_code == 200
    assert response.json() == {"available": True, "reason": None}
    assert response.headers["Cache-Control"] == "no-store"
    assert store.increments == []
    assert store.reads == [TOTAL_KEY]


def test_disponibilidade_sem_contador_esta_disponivel(tmp_path: Path) -> None:
    response = _client(tmp_path, _fake(), None).get("/analyses/availability")

    assert response.json() == {"available": True, "reason": None}
    assert response.headers["Cache-Control"] == "no-store"


def test_disponibilidade_de_pais_bloqueado_nao_le_a_contagem(tmp_path: Path) -> None:
    store = FakeUsageStore()
    client = _client(tmp_path, _fake(), store, settings=fake_settings(allow_any_country=False))

    response = client.get("/analyses/availability", headers={COUNTRY_HEADER: "PT"})

    assert response.json() == {"available": False, "reason": "region"}
    assert response.headers["Cache-Control"] == "no-store"
    assert store.reads == []


def test_disponibilidade_com_total_no_teto_diz_daily_limit_sem_incrementar(
    tmp_path: Path,
) -> None:
    store = FakeUsageStore({TOTAL_KEY: DAILY_LIMIT})
    client = _client(tmp_path, _fake(), store)

    response = client.get("/analyses/availability", headers=IP_HEADERS)

    assert response.json() == {"available": False, "reason": "daily_limit"}
    assert response.headers["Cache-Control"] == "no-store"
    assert store.increments == []
    assert store.values == {TOTAL_KEY: DAILY_LIMIT}


def test_disponibilidade_com_leitura_que_falha_continua_disponivel(tmp_path: Path) -> None:
    client = _client(tmp_path, _fake(), failing_store())

    response = client.get("/analyses/availability", headers=IP_HEADERS)

    assert response.json() == {"available": True, "reason": None}
    assert response.headers["Cache-Control"] == "no-store"
