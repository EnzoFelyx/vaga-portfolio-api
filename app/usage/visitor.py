"""Quem é o visitante: o IP que a Vercel coloca no pedido, nunca guardado nem registrado.

Só o `HMAC-SHA256` (dia + IP, com o segredo) vira chave no Redis; o IP não aparece em log, erro
nem chave. Os cabeçalhos só são confiáveis atrás da Vercel, que os sobrescreve.
"""

import hmac
import ipaddress
from collections.abc import Mapping
from hashlib import sha256

from app.usage.day import UsageDay

IP_HEADERS = ("x-vercel-forwarded-for", "x-real-ip")
# Balde de quem chega sem IP válido.
UNKNOWN_VISITOR = "unknown"
_IPV6_PREFIX = 64
KEY_PREFIX = "usage"


def _normalize(raw: str) -> str | None:
    """IPv4 como está; IPv6 agrupado em /64; IPv4 mapeado em IPv6 conta como IPv4."""
    try:
        first = raw.split(",")[0].strip()
        # Tira o identificador de escopo do IPv6 (`fe80::1%eth0`), que não faz parte do endereço.
        address = ipaddress.ip_address(first.split("%")[0])
    except ValueError:
        return None
    if isinstance(address, ipaddress.IPv6Address):
        if address.ipv4_mapped is not None:
            return str(address.ipv4_mapped)
        return str(ipaddress.ip_network(f"{address}/{_IPV6_PREFIX}", strict=False))
    return str(address)


def visitor_id(headers: Mapping[str, str]) -> str:
    """Identificador do visitante: o primeiro cabeçalho com IP válido, ou o balde comum."""
    for name in IP_HEADERS:
        value = headers.get(name)
        normalized = _normalize(value) if value is not None else None
        if normalized is not None:
            return normalized
    return UNKNOWN_VISITOR


def visitor_key(secret: str, day: UsageDay, visitor: str) -> str:
    """Chave do visitante no dia: HMAC-SHA256 de dia + visitante, em hexadecimal."""
    digest = hmac.new(secret.encode(), f"{day.label}|{visitor}".encode(), sha256).hexdigest()
    return f"{KEY_PREFIX}:visitor:{digest}"


def total_key(day: UsageDay) -> str:
    """Chave do total do dia (sem dado de visitante)."""
    return f"{KEY_PREFIX}:total:{day.label}"
