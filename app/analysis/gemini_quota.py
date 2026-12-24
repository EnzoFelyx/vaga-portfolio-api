"""Lê o corpo do erro 429 do Gemini só para decidir se vale tentar de novo.

O corpo do erro pode ecoar o pedido (com o texto da vaga): nada daqui vai para o log nem para a
resposta. Só saem um booleano e um número de segundos.

ATENÇÃO: a documentação do Gemini não descreve o corpo do 429 (só `error.code` e `error.message`).
O formato lido aqui (`QuotaFailure.violations[].quotaId` e `RetryInfo.retryDelay`, do padrão
`google.rpc`) não foi confirmado com um 429 de verdade. O que não for reconhecido cai no caso
seguro: não é cota diária e não há espera sugerida, então a chamada tenta de novo poucas vezes.
"""

import re

# O `quotaId` das cotas diárias tem "PerDay" no nome (por exemplo
# `GenerateRequestsPerDayPerProjectPerModel-FreeTier`). Cota por minuto tem "PerMinute".
_DAILY_QUOTA = re.compile(r"perday", re.IGNORECASE)
# `retryDelay` vem como duração em segundos: "34s" ou "34.5s".
_DELAY = re.compile(r"(\d+(?:\.\d+)?)s")
_QUOTA_FAILURE_TYPE = "QuotaFailure"
_RETRY_INFO_TYPE = "RetryInfo"


def _error_details(body: object) -> list[dict[str, object]]:
    """Lista `error.details` do corpo, ignorando o que não tiver o formato esperado."""
    error = body.get("error") if isinstance(body, dict) else None
    details = error.get("details") if isinstance(error, dict) else None
    if not isinstance(details, list):
        return []
    return [item for item in details if isinstance(item, dict)]


def _is_type(detail: dict[str, object], suffix: str) -> bool:
    kind = detail.get("@type")
    return isinstance(kind, str) and kind.endswith(suffix)


def is_daily_quota_exhausted(body: object) -> bool:
    """`True` se alguma violação de cota é diária: tentar de novo no mesmo dia não adianta."""
    for detail in _error_details(body):
        if not _is_type(detail, _QUOTA_FAILURE_TYPE):
            continue
        violations = detail.get("violations")
        for violation in violations if isinstance(violations, list) else []:
            if not isinstance(violation, dict):
                continue
            quota_id = violation.get("quotaId")
            if isinstance(quota_id, str) and _DAILY_QUOTA.search(quota_id):
                return True
    return False


def retry_delay_seconds(body: object) -> float | None:
    """Espera sugerida pelo provedor (`RetryInfo.retryDelay`), ou `None` se não veio."""
    for detail in _error_details(body):
        if not _is_type(detail, _RETRY_INFO_TYPE):
            continue
        delay = detail.get("retryDelay")
        match = _DELAY.fullmatch(delay) if isinstance(delay, str) else None
        if match is not None:
            return float(match.group(1))
    return None
