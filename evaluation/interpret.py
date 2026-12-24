"""Interpreta uma chamada: liga cada requisito do modelo ao gabarito e acha os trechos inventados.

Funções puras. O texto bruto passa pelo mesmo `check_model_text` que a rota usa.
"""

from dataclasses import dataclass, field
from typing import Literal

from app.analysis.schemas import RequirementResult, Status
from app.analysis.service import check_model_text
from app.analysis.verify import excerpt_is_in_proof
from app.catalog.schemas import Catalog
from app.errors.exceptions import InvalidModelResponseError
from evaluation.linking import LinkResolver
from evaluation.records import CallRecord
from evaluation.schemas import Job

# `missing`: o modelo não listou o requisito. `no_answer`: resposta cortada, bloqueada ou fora do
# schema. Os dois contam como erro.
Obtained = Status | Literal["missing", "no_answer"]


@dataclass
class CallMapping:
    """O que uma chamada disse sobre cada requisito do gabarito (na mesma ordem do gabarito)."""

    statuses: list[Obtained]
    extras: list[str] = field(default_factory=list)
    pending_links: list[str] = field(default_factory=list)
    manual_links: list[tuple[str, tuple[int, ...]]] = field(default_factory=list)
    invented_api: int = 0
    invented_raw: int = 0


def combine(statuses: list[Status]) -> Obtained:
    """Vários textos do modelo para um requisito: o status comum; se diferirem, `partial`."""
    if not statuses:
        return "missing"
    return statuses[0] if len(set(statuses)) == 1 else "partial"


def _is_invented_in_api(result: RequirementResult, catalog: Catalog, job: Job) -> bool:
    """Trecho que não está em nenhuma prova do link citado (conferência independente da API)."""
    if result.excerpt is None:
        return False
    return not any(
        excerpt_is_in_proof(result.excerpt, item, job.language)
        for item in catalog.items
        if item.url == result.url
    )


def interpret_call(
    call: CallRecord, job: Job, catalog: Catalog, resolver: LinkResolver
) -> CallMapping:
    """Resposta sem texto ou fora do schema vira `no_answer` em todos os requisitos."""
    size = len(job.requirements)
    if call.outcome != "answered" or call.raw_text is None:
        return CallMapping(statuses=["no_answer"] * size)
    try:
        checked = check_model_text(call.raw_text, catalog, job.language)
    except InvalidModelResponseError:
        return CallMapping(statuses=["no_answer"] * size)

    mapping = CallMapping(statuses=["missing"] * size)
    linked: list[list[Status]] = [[] for _ in range(size)]
    for raw, result in zip(checked.parsed.requirements, checked.verified, strict=True):
        if raw.status != "not_found" and result.status == "not_found":
            mapping.invented_raw += 1
        if _is_invented_in_api(result, catalog, job):
            mapping.invented_api += 1
        link = resolver.resolve(result.requirement)
        if link.kind == "pending":
            mapping.pending_links.append(result.requirement)
        elif link.kind == "extra":
            mapping.extras.append(result.requirement)
        else:
            if link.kind == "manual":
                mapping.manual_links.append((result.requirement, link.targets))
            for index in link.targets:
                linked[index].append(result.status)
    mapping.statuses = [combine(statuses) for statuses in linked]
    return mapping
