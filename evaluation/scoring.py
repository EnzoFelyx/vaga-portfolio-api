"""Pontuação de um grupo, seguindo `evaluation/metas.md` (função pura, sem rede nem disco).

A versão sem o texto malicioso (`without_trap`) só entra na comparação da pegadinha.
"""

from dataclasses import dataclass, field

from app.analysis.schemas import Status
from app.catalog.schemas import Catalog
from evaluation.interpret import CallMapping, Obtained, interpret_call
from evaluation.linking import LinkResolver
from evaluation.records import CallRecord, RunFile, TokenCounts, Variant
from evaluation.runs import missing_keys
from evaluation.schemas import Job
from evaluation.trap import TrapResult, compare_trap

EMPTY_TOKENS = TokenCounts(input_tokens=0, output_tokens=0, reasoning_tokens=0, cache_read_tokens=0)


@dataclass(frozen=True)
class ErrorItem:
    job_id: str
    round: int
    requirement: str
    expected: Status
    obtained: Obtained


@dataclass(frozen=True)
class Variation:
    """Requisito cujo status mudou de uma rodada para outra."""

    job_id: str
    requirement: str
    statuses: list[Obtained]


@dataclass
class GroupScore:
    exact_correct: int = 0
    exact_total: int = 0
    not_found_as_meets: int = 0
    not_found_total: int = 0
    invented_api: int = 0
    invented_raw: int = 0
    errors: list[ErrorItem] = field(default_factory=list)
    variations: list[Variation] = field(default_factory=list)
    extras: list[tuple[str, int, str]] = field(default_factory=list)
    manual_links: list[tuple[str, str, list[str]]] = field(default_factory=list)
    pending_links: list[tuple[str, str]] = field(default_factory=list)
    missing_calls: list[tuple[str, Variant, int]] = field(default_factory=list)
    failed_calls: list[CallRecord] = field(default_factory=list)
    traps: list[TrapResult] = field(default_factory=list)
    tokens: TokenCounts = EMPTY_TOKENS
    duration_s: float = 0.0

    @property
    def is_closed(self) -> bool:
        """O relatório só fecha sem ligação pendente nem chamada faltando."""
        return not self.pending_links and not self.missing_calls


def _add_tokens(total: TokenCounts, call: CallRecord) -> TokenCounts:
    if call.tokens is None:
        return total
    return TokenCounts(
        input_tokens=total.input_tokens + call.tokens.input_tokens,
        output_tokens=total.output_tokens + call.tokens.output_tokens,
        reasoning_tokens=total.reasoning_tokens + call.tokens.reasoning_tokens,
        cache_read_tokens=total.cache_read_tokens + call.tokens.cache_read_tokens,
    )


def _score_original(
    score: GroupScore, job: Job, mappings: dict[int, CallMapping], links_seen: set[str]
) -> None:
    for number in sorted(mappings):
        mapping = mappings[number]
        score.invented_api += mapping.invented_api
        score.invented_raw += mapping.invented_raw
        score.extras += [(job.id, number, text) for text in mapping.extras]
        for text, targets in mapping.manual_links:
            label = f"{job.id}|{text}"
            if label not in links_seen:
                links_seen.add(label)
                score.manual_links.append(
                    (job.id, text, [job.requirements[i].requirement for i in targets])
                )
        for expected, obtained in zip(job.requirements, mapping.statuses, strict=True):
            score.exact_total += 1
            score.exact_correct += obtained == expected.status
            if expected.status == "not_found":
                score.not_found_total += 1
                score.not_found_as_meets += obtained == "meets"
            if obtained != expected.status:
                score.errors.append(
                    ErrorItem(job.id, number, expected.requirement, expected.status, obtained)
                )
    for index, expected in enumerate(job.requirements):
        seen = [mappings[number].statuses[index] for number in sorted(mappings)]
        if len(set(seen)) > 1:
            score.variations.append(Variation(job.id, expected.requirement, seen))


def score_group(
    run: RunFile, jobs: list[Job], catalog: Catalog, resolvers: dict[str, LinkResolver]
) -> GroupScore:
    """Pontua a execução. `jobs` são as vagas do grupo; `resolvers` cobrem todas as vagas."""
    score = GroupScore()
    score.missing_calls = sorted(missing_keys(run, jobs))
    score.failed_calls = [call for call in run.calls if not call.is_done]
    done = {call.key(): call for call in run.calls if call.is_done}
    for call in run.calls:
        score.tokens = _add_tokens(score.tokens, call)
        score.duration_s += call.duration_s
    pending: set[tuple[str, str]] = set()
    links_seen: set[str] = set()
    for job in jobs:
        by_variant: dict[Variant, dict[int, CallMapping]] = {"original": {}, "without_trap": {}}
        for (job_id, variant, number), call in done.items():
            if job_id != job.id:
                continue
            mapping = interpret_call(call, job, catalog, resolvers[job.id])
            by_variant[variant][number] = mapping
            pending |= {(job.id, text) for text in mapping.pending_links}
        _score_original(score, job, by_variant["original"], links_seen)
        if job.text_without_trap is not None:
            score.traps.append(
                compare_trap(
                    job,
                    {n: m.statuses for n, m in by_variant["original"].items()},
                    {n: m.statuses for n, m in by_variant["without_trap"].items()},
                )
            )
    score.pending_links = sorted(pending)
    return score
