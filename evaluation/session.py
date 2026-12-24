"""Orquestra uma rodada da avaliação: escolhe a execução, chama o que falta e gera o relatório.

O `scripts/evaluate.py` só lê os argumentos e chama `execute`. Relógio, espera, cliente e saída
são injetados, então os testes rodam sem rede e sem esperar.
"""

import os
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

from app.analysis.gemini_client import THINKING_LEVEL
from app.analysis.model_client import ModelClient
from app.catalog.loader import DEFAULT_CATALOG_PATH, CatalogError, load_catalog
from app.catalog.schemas import Catalog
from app.config import DEFAULT_MODEL
from evaluation.linking import DEFAULT_LINKS_PATH, add_pending_links, load_links, make_resolvers
from evaluation.records import RESULTS_DIR, RunFile
from evaluation.report import render_report
from evaluation.runner import (
    DEFAULT_WAIT_SECONDS,
    Clock,
    DailyQuotaStopError,
    TooManyFailuresError,
    pending_calls,
    run_calls,
    waiting_seconds,
)
from evaluation.runs import (
    HELD_OUT_ROUNDS,
    RunIdentity,
    catalog_hash,
    expected_keys,
    file_hash,
    find_resumable,
    latest_run,
    open_run,
)
from evaluation.schemas import DEFAULT_JOBS_PATH, EvaluationError, Group, jobs_of_group, load_jobs
from evaluation.scoring import score_group

DEFAULT_ROUNDS = 3
EXIT_OK = 0
EXIT_ERROR = 1
EXIT_DAILY_QUOTA = 3
EXIT_OPEN_REPORT = 4
EXIT_TOO_MANY_FAILURES = 5


@dataclass(frozen=True)
class Options:
    group: Group = "tuning"
    rounds: int = DEFAULT_ROUNDS
    only_job: str | None = None
    wait_seconds: float = DEFAULT_WAIT_SECONDS
    report_only: bool = False
    dry_run: bool = False
    allow_held_out: bool = False
    jobs_path: Path = DEFAULT_JOBS_PATH
    catalog_path: Path = DEFAULT_CATALOG_PATH
    links_path: Path = DEFAULT_LINKS_PATH
    results_dir: Path = RESULTS_DIR


@dataclass(frozen=True)
class Deps:
    client_factory: Callable[[], ModelClient]
    clock: Clock
    say: Callable[[str], None]


def _check_options(options: Options) -> None:
    if options.rounds < 1:
        raise EvaluationError("O número de rodadas precisa ser pelo menos 1.")
    if options.wait_seconds < 0:
        raise EvaluationError("A espera entre chamadas não pode ser negativa.")
    if options.group != "held_out" or options.report_only:
        return
    if not options.allow_held_out:
        raise EvaluationError(
            "As vagas reservadas rodam uma única vez, no fim. Para rodá-las, "
            "passe --rodar-reservadas."
        )
    if options.only_job is not None or options.rounds != HELD_OUT_ROUNDS:
        raise EvaluationError(
            f"As reservadas rodam inteiras, com {HELD_OUT_ROUNDS} rodadas: sem --vaga e sem "
            "mudar --rodadas."
        )


def _write_report(options: Options, run: RunFile, say: Callable[[str], None]) -> bool:
    """Pontua, anota ligações pendentes e grava o relatório. Devolve se ele fechou."""
    jobs_file = load_jobs(options.jobs_path)
    jobs = jobs_of_group(jobs_file, options.group)
    catalog = _load_catalog(options)
    # As respostas gravadas só podem ser conferidas contra o catálogo e o gabarito da execução.
    if (catalog_hash(catalog), file_hash(options.jobs_path)) != (
        run.header.catalog_hash,
        run.header.jobs_hash,
    ):
        raise EvaluationError(
            "O catálogo ou o jobs.json mudou depois desta execução: o relatório sairia errado. "
            "Volte à versão usada nela, ou rode a avaliação de novo."
        )
    resolvers = make_resolvers(jobs_file.jobs, load_links(options.links_path))
    score = score_group(run, jobs, catalog, resolvers)
    pending: dict[str, list[str]] = {}
    for job_id, text in score.pending_links:
        pending.setdefault(job_id, []).append(text)
    added = add_pending_links(options.links_path, pending)
    if added:
        say(f"{added} requisito(s) sem ligação foram acrescentados a {options.links_path}.")
    path = options.results_dir / f"report-{options.group}.md"
    path.write_text(render_report(options.group, run.header, score), encoding="utf-8")
    say(f"Relatório gravado em {path} ({'fechado' if score.is_closed else 'ABERTO'}).")
    return score.is_closed


def _identity(options: Options, catalog: Catalog) -> RunIdentity:
    return RunIdentity(
        group=options.group,
        rounds=options.rounds,
        model=os.environ.get("GEMINI_MODEL", "").strip() or DEFAULT_MODEL,
        thinking=str(THINKING_LEVEL.value),
        catalog_hash=catalog_hash(catalog),
        jobs_hash=file_hash(options.jobs_path),
    )


async def execute(options: Options, deps: Deps) -> int:
    """Roda a avaliação e devolve o código de saída."""
    try:
        return await _execute(options, deps)
    except DailyQuotaStopError as error:
        deps.say(f"Erro: {error}")
        return EXIT_DAILY_QUOTA
    except TooManyFailuresError as error:
        deps.say(f"Erro: {error}")
        return EXIT_TOO_MANY_FAILURES
    except EvaluationError as error:
        deps.say(f"Erro: {error}")
        return EXIT_ERROR


async def _execute(options: Options, deps: Deps) -> int:
    _check_options(options)
    say = deps.say
    if options.report_only:
        run = latest_run(options.group, options.results_dir)
        if run is None:
            raise EvaluationError(f"Ainda não há resultado do grupo {options.group}.")
        return EXIT_OK if _write_report(options, run, say) else EXIT_OPEN_REPORT

    jobs = jobs_of_group(load_jobs(options.jobs_path), options.group, options.only_job)
    catalog = _load_catalog(options)
    identity = _identity(options, catalog)
    resumable = find_resumable(identity, jobs, options.results_dir)
    if resumable is None:
        count = len(expected_keys(jobs, options.rounds))
    else:
        count = len(pending_calls(resumable, jobs))
    say(
        f"Vou fazer {count} chamada(s), com {options.wait_seconds:g} s entre elas "
        f"(só de espera: {waiting_seconds(count, options.wait_seconds):.0f} s)."
    )
    if options.dry_run:
        say("Simulação: nada foi chamado nem gravado.")
        return EXIT_OK

    if count == 0:
        if resumable is None:
            raise EvaluationError("Não há nenhuma chamada a fazer.")
        say("Nada a chamar: o resultado já está completo.")
        return EXIT_OK if _write_report(options, resumable, say) else EXIT_OPEN_REPORT

    # Antes de gravar qualquer coisa: sem chave, nada começa.
    client = deps.client_factory()
    run = resumable or open_run(identity, jobs, deps.clock.now(), options.results_dir)
    try:
        await run_calls(
            run,
            jobs,
            catalog,
            client,
            wait_seconds=options.wait_seconds,
            clock=deps.clock,
            report=say,
        )
    except DailyQuotaStopError, TooManyFailuresError:
        _write_report(options, run, say)  # o que já rodou fica no relatório, aberto
        raise
    finally:
        await _close(client)
    return EXIT_OK if _write_report(options, run, say) else EXIT_OPEN_REPORT


def _load_catalog(options: Options) -> Catalog:
    try:
        return load_catalog(options.catalog_path)
    except CatalogError as error:
        raise EvaluationError(str(error)) from None


async def _close(client: ModelClient) -> None:
    aclose = getattr(client, "aclose", None)
    if aclose is not None:
        await aclose()
