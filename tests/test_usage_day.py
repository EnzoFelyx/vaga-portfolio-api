from datetime import UTC, date, datetime, timedelta
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

import pytest

from app.usage.day import EXPIRY_GRACE, usage_day

try:
    LOS_ANGELES: ZoneInfo | None = ZoneInfo("America/Los_Angeles")
except ZoneInfoNotFoundError:
    LOS_ANGELES = None

needs_zoneinfo = pytest.mark.skipif(LOS_ANGELES is None, reason="sem base de fusos (tzdata)")
YEARS = range(2024, 2031)
GRACE_SECONDS = int(EXPIRY_GRACE.total_seconds())


def _expected(moment: datetime) -> tuple[str, int]:
    assert LOS_ANGELES is not None
    local_day = moment.astimezone(LOS_ANGELES).date()
    next_day = local_day + timedelta(days=1)
    next_midnight = datetime(next_day.year, next_day.month, next_day.day, tzinfo=LOS_ANGELES)
    return local_day.isoformat(), int(next_midnight.timestamp()) + GRACE_SECONDS


def _check(moment: datetime) -> None:
    label, expires_at = _expected(moment)
    result = usage_day(moment)
    assert (result.label, result.expires_at) == (label, expires_at), moment.isoformat()


def _nth_sunday(year: int, month: int, nth: int) -> date:
    first = date(year, month, 1)
    return first + timedelta(days=(6 - first.weekday()) % 7, weeks=nth - 1)


def test_dia_de_los_angeles_vira_as_oito_horas_utc_no_inverno() -> None:
    antes = usage_day(datetime(2026, 12, 24, 7, 59, tzinfo=UTC))
    depois = usage_day(datetime(2026, 12, 24, 8, 0, tzinfo=UTC))

    assert antes.label == "2026-12-23"
    assert depois.label == "2026-12-24"


def test_dia_de_los_angeles_vira_as_sete_horas_utc_no_verao() -> None:
    assert usage_day(datetime(2026, 7, 1, 6, 59, tzinfo=UTC)).label == "2026-06-30"
    assert usage_day(datetime(2026, 7, 1, 7, 0, tzinfo=UTC)).label == "2026-07-01"


def test_expiracao_e_o_fim_do_dia_local_mais_uma_hora() -> None:
    result = usage_day(datetime(2026, 12, 24, 12, 0, tzinfo=UTC))

    fim_do_dia = datetime(2026, 12, 25, 8, 0, tzinfo=UTC)
    assert result.expires_at == int(fim_do_dia.timestamp()) + 3600


@needs_zoneinfo
def test_instante_com_fuso_de_los_angeles_da_o_mesmo_dia() -> None:
    assert LOS_ANGELES is not None
    instante = datetime(2026, 12, 24, 7, 59, tzinfo=UTC)

    assert usage_day(instante.astimezone(LOS_ANGELES)) == usage_day(instante)


@needs_zoneinfo
@pytest.mark.parametrize("year", YEARS)
def test_dia_acompanha_o_zoneinfo_ao_redor_do_inicio_do_horario_de_verao(year: int) -> None:
    start = _nth_sunday(year, 3, 2)
    base = datetime(start.year, start.month, start.day, 10, tzinfo=UTC)
    for minutes in range(-180, 181, 15):
        _check(base + timedelta(minutes=minutes))
    for hours in range(-72, 73):
        _check(base + timedelta(hours=hours))


@needs_zoneinfo
@pytest.mark.parametrize("year", YEARS)
def test_dia_acompanha_o_zoneinfo_ao_redor_do_fim_do_horario_de_verao(year: int) -> None:
    end = _nth_sunday(year, 11, 1)
    base = datetime(end.year, end.month, end.day, 9, tzinfo=UTC)
    for minutes in range(-180, 181, 15):
        _check(base + timedelta(minutes=minutes))
    for hours in range(-72, 73):
        _check(base + timedelta(hours=hours))


@needs_zoneinfo
@pytest.mark.parametrize("year", YEARS)
def test_dia_acompanha_o_zoneinfo_de_hora_em_hora_o_ano_inteiro(year: int) -> None:
    moment = datetime(year, 1, 1, tzinfo=UTC)
    end = datetime(year + 1, 1, 1, tzinfo=UTC)
    while moment < end:
        _check(moment)
        moment += timedelta(hours=1)


@needs_zoneinfo
@pytest.mark.parametrize("year", YEARS)
def test_dia_acompanha_o_zoneinfo_na_meia_noite_local_em_minutos(year: int) -> None:
    for month in range(1, 13):
        for offset_hours in (7, 8):
            midnight = datetime(year, month, 15, offset_hours, tzinfo=UTC)
            for minutes in range(-5, 6):
                _check(midnight + timedelta(minutes=minutes))
