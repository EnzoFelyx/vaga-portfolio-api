"""Identidade da execução: hashes, quais chamadas faltam e a regra das vagas reservadas."""

import hashlib
import json
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

from app.analysis.gemini_client import MAX_OUTPUT_TOKENS
from app.analysis.prompt import (
    INSTRUCTIONS,
    RESPONSE_SCHEMA,
    render_catalog,
    render_job_message,
)
from app.catalog.schemas import Catalog
from evaluation.records import RESULTS_DIR, RunFile, RunHeader, Variant, list_runs
from evaluation.schemas import EvaluationError, Group, Job

HELD_OUT_ROUNDS = 3
HASH_LENGTH = 12


def _hash(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()[:HASH_LENGTH]


def instructions_hash() -> str:
    """Hash do que define o pedido além da vaga e do catálogo: instruções, moldura da vaga, schema
    da resposta e limite de saída."""
    schema = json.dumps(RESPONSE_SCHEMA, sort_keys=True, ensure_ascii=False)
    parts = [INSTRUCTIONS, render_job_message(""), schema, str(MAX_OUTPUT_TOKENS)]
    return _hash("\n---\n".join(parts).encode())


def catalog_hash(catalog: Catalog) -> str:
    """Hash do catálogo inteiro e de como ele aparece no pedido, nos dois idiomas."""
    parts = [
        catalog.model_dump_json(),
        render_catalog(catalog, "pt"),
        render_catalog(catalog, "en"),
    ]
    return _hash("\n---\n".join(parts).encode())


def file_hash(path: Path) -> str:
    try:
        return _hash(path.read_bytes())
    except OSError as error:
        raise EvaluationError(f"Não consegui ler {path} ({type(error).__name__})") from None


def expected_keys(jobs: list[Job], rounds: int) -> set[tuple[str, Variant, int]]:
    """Todas as chamadas de um grupo: a vaga com pegadinha roda também sem o texto malicioso."""
    keys: set[tuple[str, Variant, int]] = set()
    for job in jobs:
        variants: list[Variant] = ["original"]
        if job.text_without_trap is not None:
            variants.append("without_trap")
        keys |= {
            (job.id, variant, number) for variant in variants for number in range(1, rounds + 1)
        }
    return keys


def missing_keys(run: RunFile, jobs: list[Job]) -> set[tuple[str, Variant, int]]:
    return expected_keys(jobs, run.header.rounds) - run.done_keys()


@dataclass(frozen=True)
class RunIdentity:
    """O que precisa ser igual para duas chamadas valerem na mesma execução."""

    group: Group
    rounds: int
    model: str
    thinking: str
    catalog_hash: str
    jobs_hash: str

    def header(self, now: datetime) -> RunHeader:
        started = now.strftime("%Y%m%dT%H%M%S")
        instructions = instructions_hash()
        return RunHeader(
            run_id=f"{started}-{_hash(repr((self, instructions)).encode())[:8]}",
            group=self.group,
            started_at=now.isoformat(),
            rounds=self.rounds,
            model=self.model,
            thinking=self.thinking,
            instructions_hash=instructions,
            catalog_hash=self.catalog_hash,
            jobs_hash=self.jobs_hash,
        )


def _same_identity(header: RunHeader, identity: RunIdentity) -> bool:
    return header.fingerprint() == (
        identity.group,
        identity.rounds,
        identity.model,
        identity.thinking,
        instructions_hash(),
        identity.catalog_hash,
        identity.jobs_hash,
    )


def find_resumable(
    identity: RunIdentity, jobs: list[Job], results_dir: Path = RESULTS_DIR
) -> RunFile | None:
    """A última execução, se a identidade é a mesma; `None` se é preciso começar outra.

    Vagas reservadas: recusa se já existe resultado completo, ou incompleto de outra identidade.
    Só a mesma execução interrompida continua. Execução sem nenhuma resposta (por exemplo, chave
    errada) não é resultado e não bloqueia.
    """
    runs = list_runs(identity.group, results_dir)
    if identity.group == "held_out":
        runs = [run for run in runs if run.done_keys()]
    latest = runs[-1] if runs else None
    if latest is not None and _same_identity(latest.header, identity):
        if identity.group == "held_out" and not missing_keys(latest, jobs):
            raise EvaluationError(
                "As vagas reservadas já têm resultado completo. Elas rodam uma única vez."
            )
        return latest
    if identity.group == "held_out" and runs:
        raise EvaluationError(
            "As vagas reservadas já têm resultado, de outras instruções, catálogo, modelo ou "
            "raciocínio. Elas rodam uma única vez: não repita."
        )
    return None


def open_run(
    identity: RunIdentity, jobs: list[Job], now: datetime, results_dir: Path = RESULTS_DIR
) -> RunFile:
    """Continua a execução que for a mesma; senão começa uma nova (arquivo novo)."""
    resumable = find_resumable(identity, jobs, results_dir)
    if resumable is not None:
        return resumable
    header = identity.header(now)
    return RunFile.create(results_dir / f"{identity.group}-{header.run_id}.jsonl", header)


def latest_run(group: Group, results_dir: Path = RESULTS_DIR) -> RunFile | None:
    runs = list_runs(group, results_dir)
    return runs[-1] if runs else None
