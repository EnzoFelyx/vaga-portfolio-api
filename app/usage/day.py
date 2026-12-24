"""O dia da contagem: vira à meia-noite de America/Los_Angeles, quando a cota do Gemini zera.

Função pura com a regra do horário de verão dos EUA, em vez de `zoneinfo`, que falha quando o
sistema não tem a base de fusos (tzdata). Vale de 2007 em diante; os testes comparam com o
`zoneinfo`.
"""

from dataclasses import dataclass
from datetime import UTC, date, datetime, timedelta

_PST_OFFSET = timedelta(hours=-8)
_PDT_OFFSET = timedelta(hours=-7)
# O horário de verão começa às 2h locais (PST) e termina às 2h locais (PDT).
_DST_START_HOUR_UTC = 10
_DST_END_HOUR_UTC = 9
_MARCH = 3
_NOVEMBER = 11
# Sobra depois do fim do dia, para a chave não expirar no meio da virada.
EXPIRY_GRACE = timedelta(hours=1)


@dataclass(frozen=True)
class UsageDay:
    """Um dia de contagem: o rótulo (`AAAA-MM-DD`, no fuso de Los Angeles) e quando expira."""

    label: str
    expires_at: int


def _nth_sunday(year: int, month: int, nth: int) -> date:
    first = date(year, month, 1)
    first_sunday = first + timedelta(days=(6 - first.weekday()) % 7)
    return first_sunday + timedelta(weeks=nth - 1)


def _is_dst(moment: datetime) -> bool:
    """Horário de verão dos EUA: do 2º domingo de março (10h UTC) ao 1º de novembro (9h UTC)."""
    year = moment.year
    start_day = _nth_sunday(year, _MARCH, 2)
    end_day = _nth_sunday(year, _NOVEMBER, 1)
    start = datetime(
        start_day.year, start_day.month, start_day.day, _DST_START_HOUR_UTC, tzinfo=UTC
    )
    end = datetime(end_day.year, end_day.month, end_day.day, _DST_END_HOUR_UTC, tzinfo=UTC)
    return start <= moment < end


def _local_midnight_utc(day: date) -> datetime:
    """Instante UTC da meia-noite local do `day`. A troca de horário é às 2h, nunca à meia-noite."""
    midnight = datetime(day.year, day.month, day.day, tzinfo=UTC)
    summer = midnight - _PDT_OFFSET
    return summer if _is_dst(summer) else midnight - _PST_OFFSET


def usage_day(now: datetime) -> UsageDay:
    """O dia de contagem de `now` (que precisa ter fuso)."""
    moment = now.astimezone(UTC)
    local = moment + (_PDT_OFFSET if _is_dst(moment) else _PST_OFFSET)
    today = local.date()
    next_midnight = _local_midnight_utc(today + timedelta(days=1))
    return UsageDay(
        label=today.isoformat(), expires_at=int((next_midnight + EXPIRY_GRACE).timestamp())
    )
