"""Contagem de análises por visitante e no total, por dia.

A decisão usa o número devolvido pelo `INCR` (atômico), nunca ler e depois gravar. Se a contagem
falhar por qualquer motivo, a análise continua: o aviso no log leva só o tipo do erro.
"""

import logging
from collections.abc import Callable, Mapping
from datetime import UTC, datetime
from typing import Annotated

from fastapi import Depends, Request

from app.errors.exceptions import DailyLimitReachedError, VisitorLimitError
from app.limits import DAILY_LIMIT, VISITOR_DAILY_LIMIT
from app.usage.day import usage_day
from app.usage.store import UsageStore
from app.usage.visitor import total_key, visitor_id, visitor_key

logger = logging.getLogger(__name__)


def _utc_now() -> datetime:
    return datetime.now(UTC)


class UsageCounter:
    def __init__(
        self, store: UsageStore, secret: str, clock: Callable[[], datetime] = _utc_now
    ) -> None:
        self._store = store
        self._secret = secret
        self._clock = clock

    async def count(self, headers: Mapping[str, str]) -> None:
        """Conta uma análise. Levanta `VisitorLimitError` ou `DailyLimitReachedError`.

        Primeiro o visitante; só se ele passar, uma segunda transação conta o total. O dia é
        calculado uma vez, para as duas chaves ficarem no mesmo dia.
        """
        day = usage_day(self._clock())
        try:
            visitor_count = await self._store.increment(
                visitor_key(self._secret, day, visitor_id(headers)), day.expires_at
            )
            if visitor_count > VISITOR_DAILY_LIMIT:
                raise VisitorLimitError("Visitante no limite")
            # Com o teto do dia já estourado, a tentativa ainda consome uma unidade do
            # visitante e o total segue subindo: de propósito, a decisão usa só o `INCR`.
            total_count = await self._store.increment(total_key(day), day.expires_at)
        except VisitorLimitError:
            raise
        except Exception as error:
            logger.warning("Contagem de uso falhou: %s", type(error).__name__)
            return
        if total_count > DAILY_LIMIT:
            raise DailyLimitReachedError("Teto do dia")

    async def daily_limit_reached(self) -> bool:
        """Lê o total do dia sem incrementar. Se a leitura falhar, considera disponível."""
        day = usage_day(self._clock())
        try:
            return await self._store.read(total_key(day)) >= DAILY_LIMIT
        except Exception as error:
            logger.warning("Leitura da contagem falhou: %s", type(error).__name__)
            return False


def get_usage_counter(request: Request) -> UsageCounter | None:
    """Dependência: o contador criado ao ligar, ou `None` se a contagem está desligada."""
    counter: UsageCounter | None = getattr(request.app.state, "usage_counter", None)
    return counter


UsageCounterDep = Annotated[UsageCounter | None, Depends(get_usage_counter)]
