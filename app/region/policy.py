"""Decide se o país da pessoa é atendido, pelo cabeçalho que a Vercel coloca no pedido.

O cabeçalho só é confiável quando o pedido passa pela Vercel, que o sobrescreve. O navegador
precisa chamar a API direto: um intermediário (rota do próprio site, por exemplo) trocaria o país
da pessoa pelo do servidor. O país nunca vai para o log.
"""

import re
from typing import Annotated

from fastapi import Depends, Request

from app.config import SettingsDep
from app.errors.exceptions import RegionNotAvailableError
from app.region.countries import BLOCKED_COUNTRIES

COUNTRY_HEADER = "x-vercel-ip-country"
_COUNTRY_CODE = re.compile(r"[A-Z]{2}")
# Código da Vercel para país desconhecido (`XX` é reservado no ISO 3166-1).
_UNKNOWN_COUNTRY = "XX"


def is_country_served(code: str | None) -> bool:
    """`True` só para um código válido que não está na lista de bloqueio.

    País ausente, vazio ou fora do formato `AA` é tratado como bloqueado.
    """
    if code is None:
        return False
    normalized = code.strip().upper()
    if _COUNTRY_CODE.fullmatch(normalized) is None or normalized == _UNKNOWN_COUNTRY:
        return False
    return normalized not in BLOCKED_COUNTRIES


def request_is_served(request: Request, *, allow_any_country: bool) -> bool:
    """Lê o país do cabeçalho; a configuração explícita (só fora de produção) libera tudo."""
    return allow_any_country or is_country_served(request.headers.get(COUNTRY_HEADER))


def require_served_region(request: Request, settings: SettingsDep) -> None:
    """Dependência da rota: levanta 403 antes de qualquer chamada ao modelo."""
    if not request_is_served(request, allow_any_country=settings.allow_any_country):
        raise RegionNotAvailableError("País não atendido")


ServedRegionDep = Annotated[None, Depends(require_served_region)]
