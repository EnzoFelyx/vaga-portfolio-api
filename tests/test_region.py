import logging
from pathlib import Path

import pytest

from app.region.countries import BLOCKED_COUNTRIES
from app.region.policy import COUNTRY_HEADER, is_country_served
from tests.endpoint_support import (
    EXCERPT_A,
    JOB_TEXT,
    make_client,
    post_analysis,
    raw_response,
    requirement,
)
from tests.fake_model import FakeModelClient
from tests.settings import fake_settings

REGION_MESSAGE = (
    "Esta análise ainda não está disponível no seu país. O resto do portfólio funciona normalmente."
)
FORBIDDEN_BODY = {"code": "region_not_available", "message": REGION_MESSAGE}
SERVED = {COUNTRY_HEADER: "BR"}
BLOCKED = {COUNTRY_HEADER: "PT"}


def _fake() -> FakeModelClient:
    return FakeModelClient(raw_response(requirement("Python", "meets", "projeto-a", EXCERPT_A)))


@pytest.mark.parametrize("code", ["BR", "US", "JP", "AR", "CA"])
def test_pais_fora_da_lista_e_atendido(code: str) -> None:
    assert is_country_served(code) is True


@pytest.mark.parametrize("code", sorted(BLOCKED_COUNTRIES))
def test_todo_pais_da_lista_de_bloqueio_nao_e_atendido(code: str) -> None:
    assert is_country_served(code) is False


@pytest.mark.parametrize("code", ["PT", "GB", "CH", "GF", "NO", "IS", "LI", "AX", "DE", "FR"])
def test_paises_esperados_estao_bloqueados(code: str) -> None:
    assert code in BLOCKED_COUNTRIES
    assert is_country_served(code) is False


@pytest.mark.parametrize(
    "code",
    [None, "", "  ", "XX", "T1", "BRA", "B", "1A", "B R", "B-"],
    ids=[
        "ausente",
        "vazio",
        "espaços",
        "XX",
        "T1",
        "BRA",
        "uma letra",
        "dígito",
        "espaço",
        "traço",
    ],
)
def test_codigo_ausente_ou_invalido_nao_e_atendido(code: str | None) -> None:
    assert is_country_served(code) is False


def test_minusculo_valido_e_normalizado() -> None:
    assert is_country_served("br") is True
    assert is_country_served("pt") is False
    assert is_country_served(" BR ") is True


def test_post_de_pais_bloqueado_da_403_sem_chamar_o_modelo(tmp_path: Path) -> None:
    fake = _fake()

    response = post_analysis(
        tmp_path, fake, headers=BLOCKED, settings=fake_settings(allow_any_country=False)
    )

    assert response.status_code == 403
    assert response.json() == FORBIDDEN_BODY
    assert fake.requests == []


def test_post_com_corpo_invalido_de_pais_bloqueado_da_403_e_nao_422(tmp_path: Path) -> None:
    fake = _fake()
    client = make_client(tmp_path, fake, settings=fake_settings(allow_any_country=False))

    response = client.post("/analyses", json={"text": "", "language": "xx"}, headers=BLOCKED)

    assert response.status_code == 403
    assert response.json() == FORBIDDEN_BODY
    assert fake.requests == []


def test_post_sem_cabecalho_de_pais_da_403(tmp_path: Path) -> None:
    fake = _fake()

    response = post_analysis(tmp_path, fake, settings=fake_settings(allow_any_country=False))

    assert response.status_code == 403
    assert response.json() == FORBIDDEN_BODY
    assert fake.requests == []


def test_post_de_pais_atendido_da_200_e_chama_o_modelo(tmp_path: Path) -> None:
    fake = _fake()

    response = post_analysis(
        tmp_path,
        fake,
        text=JOB_TEXT,
        headers=SERVED,
        settings=fake_settings(allow_any_country=False),
    )

    assert response.status_code == 200
    assert len(fake.requests) == 1


def test_post_com_pais_em_minusculo_valido_da_200(tmp_path: Path) -> None:
    fake = _fake()

    response = post_analysis(
        tmp_path,
        fake,
        headers={COUNTRY_HEADER: "br"},
        settings=fake_settings(allow_any_country=False),
    )

    assert response.status_code == 200


def test_allow_any_country_libera_o_post_sem_cabecalho(tmp_path: Path) -> None:
    fake = _fake()

    response = post_analysis(tmp_path, fake, settings=fake_settings(allow_any_country=True))

    assert response.status_code == 200
    assert len(fake.requests) == 1


@pytest.mark.parametrize(
    ("headers", "expected"),
    [(SERVED, True), (BLOCKED, False), (None, False), ({COUNTRY_HEADER: "XX"}, False)],
    ids=["BR", "PT", "ausente", "XX"],
)
def test_availability_reflete_o_pais(
    tmp_path: Path, headers: dict[str, str] | None, expected: bool
) -> None:
    client = make_client(tmp_path, _fake(), settings=fake_settings(allow_any_country=False))

    response = client.get("/analyses/availability", headers=headers)

    assert response.status_code == 200
    assert response.json() == {"available": expected, "reason": None if expected else "region"}
    assert response.headers["Cache-Control"] == "no-store"


def test_availability_com_allow_any_country_e_sempre_true(tmp_path: Path) -> None:
    client = make_client(tmp_path, _fake(), settings=fake_settings(allow_any_country=True))

    response = client.get("/analyses/availability")

    assert response.json() == {"available": True, "reason": None}
    assert response.headers["Cache-Control"] == "no-store"


@pytest.mark.parametrize("allow_any_country", [False, True])
def test_codigo_do_pais_nunca_aparece_no_log(
    tmp_path: Path, caplog: pytest.LogCaptureFixture, allow_any_country: bool
) -> None:
    caplog.set_level(logging.DEBUG)
    # Código fictício e único: a busca não bate em texto comum do log.
    unserved = {COUNTRY_HEADER: "ZZ"}
    client = make_client(
        tmp_path, _fake(), settings=fake_settings(allow_any_country=allow_any_country)
    )
    body = {"text": JOB_TEXT, "language": "pt"}

    client.post("/analyses", json=body, headers=unserved)
    client.post("/analyses", json={"text": "", "language": "xx"}, headers=unserved)
    client.get("/analyses/availability", headers=unserved)
    client.post("/analyses", json=body, headers=SERVED)

    assert "ZZ" not in caplog.text
    assert COUNTRY_HEADER not in caplog.text.lower()
