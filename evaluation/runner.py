"""Executa as chamadas que faltam, com o `ModelClient` e o `build_model_request` da API."""

from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from datetime import datetime

from app.analysis.model_client import DiscardedResponseError, ModelClient, TokenUsage
from app.analysis.prompt import build_model_request
from app.catalog.schemas import Catalog
from app.errors.exceptions import (
    ApiError,
    DailyQuotaExhaustedError,
)
from evaluation.records import CallRecord, Outcome, RunFile, TokenCounts, Variant
from evaluation.runs import missing_keys
from evaluation.schemas import EvaluationError, Job

# Espera padrão entre chamadas: 5 s dão 12 chamadas por minuto, abaixo de 15. O limite de 15 por
# minuto vem de medição de terceiros, não de número oficial do Google; confirmar na rodada.
DEFAULT_WAIT_SECONDS = 5.0
# Falhas seguidas que param a execução: o formato do 429 real ainda não foi confirmado.
MAX_CONSECUTIVE_FAILURES = 3


class DailyQuotaStopError(EvaluationError):
    """A cota do dia acabou. O que já foi gravado fica; rode de novo amanhã."""


class TooManyFailuresError(EvaluationError):
    """Falhas seguidas demais: parou para não gastar a cota à toa."""


@dataclass(frozen=True)
class Clock:
    """Relógio e espera injetados, para os testes não esperarem de verdade."""

    now: Callable[[], datetime]
    monotonic: Callable[[], float]
    sleep: Callable[[float], Awaitable[None]]


def pending_calls(run: RunFile, jobs: list[Job]) -> list[tuple[Job, Variant, int]]:
    """Chamadas que faltam, por rodada e depois por vaga."""
    missing = missing_keys(run, jobs)
    return [
        (job, variant, number)
        for number in range(1, run.header.rounds + 1)
        for job in jobs
        for variant in ("original", "without_trap")
        if (job.id, variant, number) in missing
    ]


def waiting_seconds(calls: int, wait_seconds: float) -> float:
    """Tempo só de espera: entre duas chamadas, nunca antes da primeira."""
    return max(calls - 1, 0) * wait_seconds


def _counts(usage: TokenUsage) -> TokenCounts:
    return TokenCounts(
        input_tokens=usage.input_tokens,
        output_tokens=usage.output_tokens,
        reasoning_tokens=usage.reasoning_tokens,
        cache_read_tokens=usage.cache_read_tokens,
    )


def _record(
    job: Job,
    variant: Variant,
    number: int,
    outcome: Outcome,
    clock: Clock,
    started: float,
    **extra: object,
) -> CallRecord:
    return CallRecord.model_validate(
        {
            "job_id": job.id,
            "variant": variant,
            "round": number,
            "outcome": outcome,
            "duration_s": round(clock.monotonic() - started, 3),
            "at": clock.now().isoformat(),
            **extra,
        }
    )


async def _call_once(
    client: ModelClient, catalog: Catalog, job: Job, variant: Variant, number: int, clock: Clock
) -> CallRecord:
    text = job.text if variant == "original" else job.text_without_trap
    if text is None:
        raise EvaluationError(f"A vaga {job.id} não tem texto sem a pegadinha.")
    request = build_model_request(catalog, text, job.language)
    started = clock.monotonic()
    try:
        output = await client.analyze(request)
    except DailyQuotaExhaustedError:
        raise DailyQuotaStopError(
            "A cota do dia do Gemini acabou. O que já rodou está gravado: "
            "rode o script de novo amanhã para continuar de onde parou."
        ) from None
    except DiscardedResponseError as error:
        usage = _counts(error.usage)
        return _record(job, variant, number, "discarded", clock, started, tokens=usage)
    except ApiError as error:
        return _record(job, variant, number, "failed", clock, started, failure=type(error).__name__)
    return _record(
        job,
        variant,
        number,
        "answered",
        clock,
        started,
        raw_text=output.text,
        tokens=_counts(output.usage),
    )


async def run_calls(
    run: RunFile,
    jobs: list[Job],
    catalog: Catalog,
    client: ModelClient,
    *,
    wait_seconds: float,
    clock: Clock,
    report: Callable[[str], None] = lambda _message: None,
) -> int:
    """Faz só as chamadas que faltam. Devolve quantas fez. Cada uma é gravada na hora."""
    todo = pending_calls(run, jobs)
    made = 0
    failures_in_a_row = 0
    for index, (job, variant, number) in enumerate(todo):
        if index > 0:
            await clock.sleep(wait_seconds)
        record = await _call_once(client, catalog, job, variant, number, clock)
        run.append(record)
        made += 1
        report(f"[{index + 1}/{len(todo)}] {job.id} ({variant}, rodada {number}): {record.outcome}")
        failures_in_a_row = failures_in_a_row + 1 if record.outcome == "failed" else 0
        if failures_in_a_row >= MAX_CONSECUTIVE_FAILURES:
            raise TooManyFailuresError(
                f"{MAX_CONSECUTIVE_FAILURES} falhas seguidas ({record.failure}). Parei para não "
                "gastar a cota. Veja o erro, e rode de novo para continuar de onde parou."
            )
    return made
