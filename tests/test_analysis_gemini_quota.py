"""Leitura do corpo do 429 do Gemini: funções puras, sem rede."""

import pytest

from app.analysis.gemini_quota import is_daily_quota_exhausted, retry_delay_seconds

QUOTA = "type.googleapis.com/google.rpc.QuotaFailure"
RETRY = "type.googleapis.com/google.rpc.RetryInfo"


def _body(*details: object) -> dict[str, object]:
    return {"error": {"code": 429, "details": list(details)}}


def _quota(quota_id: object) -> dict[str, object]:
    return {"@type": QUOTA, "violations": [{"quotaId": quota_id}]}


MALFORMED: list[object] = [
    None,
    "texto",
    [],
    42,
    {},
    {"error": None},
    {"error": "x"},
    {"error": {}},
    {"error": {"details": None}},
    {"error": {"details": "x"}},
    {"error": {"details": {"@type": QUOTA}}},
    {"error": {"details": [None, "x", 3]}},
]


def test_cota_por_dia_esgotada_e_reconhecida() -> None:
    body = _body(_quota("GenerateRequestsPerDayPerProjectPerModel-FreeTier"))

    assert is_daily_quota_exhausted(body) is True


def test_cota_por_dia_ignora_maiusculas() -> None:
    assert is_daily_quota_exhausted(_body(_quota("requestsperday"))) is True


def test_cota_por_minuto_nao_e_cota_diaria() -> None:
    body = _body(_quota("GenerateRequestsPerMinutePerProjectPerModel-FreeTier"))

    assert is_daily_quota_exhausted(body) is False


def test_cota_diaria_em_qualquer_violacao_vale() -> None:
    detail = {
        "@type": QUOTA,
        "violations": [{"quotaId": "PerMinute"}, "lixo", {"quotaId": 3}, {"quotaId": "PerDay"}],
    }

    assert is_daily_quota_exhausted(_body(detail)) is True


def test_quota_id_fora_de_quota_failure_e_ignorado() -> None:
    detail = {"@type": RETRY, "violations": [{"quotaId": "PerDay"}]}

    assert is_daily_quota_exhausted(_body(detail)) is False


def test_sem_detalhes_nao_e_cota_diaria() -> None:
    assert is_daily_quota_exhausted(_body()) is False


@pytest.mark.parametrize("violations", [None, "x", {"quotaId": "PerDay"}])
def test_violacoes_malformadas_nao_sao_cota_diaria(violations: object) -> None:
    detail = {"@type": QUOTA, "violations": violations}

    assert is_daily_quota_exhausted(_body(detail)) is False


@pytest.mark.parametrize("body", MALFORMED)
def test_cota_diaria_com_corpo_malformado_e_falso(body: object) -> None:
    assert is_daily_quota_exhausted(body) is False


@pytest.mark.parametrize(
    ("delay", "expected"),
    [("34s", 34.0), ("34.5s", 34.5), ("0s", 0.0), ("7.250s", 7.25)],
)
def test_espera_sugerida_e_lida_em_segundos(delay: str, expected: float) -> None:
    assert retry_delay_seconds(_body({"@type": RETRY, "retryDelay": delay})) == expected


def test_espera_sugerida_acha_o_retry_info_entre_outros_detalhes() -> None:
    body = _body(_quota("PerMinute"), {"@type": RETRY, "retryDelay": "9s"})

    assert retry_delay_seconds(body) == 9.0


@pytest.mark.parametrize("delay", ["abc", "34", "1m", "-3s", "", None, 34, ["34s"]])
def test_espera_sugerida_invalida_vira_none(delay: object) -> None:
    assert retry_delay_seconds(_body({"@type": RETRY, "retryDelay": delay})) is None


def test_espera_sugerida_ausente_vira_none() -> None:
    assert retry_delay_seconds(_body({"@type": RETRY})) is None
    assert retry_delay_seconds(_body(_quota("PerMinute"))) is None


@pytest.mark.parametrize("body", MALFORMED)
def test_espera_sugerida_com_corpo_malformado_e_none(body: object) -> None:
    assert retry_delay_seconds(body) is None
