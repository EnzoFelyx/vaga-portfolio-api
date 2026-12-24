"""Schemas fechados do `jobs.json` (vagas e gabarito) e a leitura do arquivo."""

from collections import Counter
from pathlib import Path
from typing import Literal, Self

from pydantic import BaseModel, ConfigDict, Field, ValidationError, model_validator

from app.analysis.schemas import Status
from app.catalog.schemas import Language

Group = Literal["tuning", "held_out"]
EVALUATION_DIR = Path(__file__).parent
DEFAULT_JOBS_PATH = EVALUATION_DIR / "jobs.json"


class EvaluationError(Exception):
    """Problema esperado da avaliação, com mensagem em pt-BR para quem roda o script."""


class _Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class ExpectedRequirement(_Strict):
    """Um requisito do gabarito e o status certo."""

    requirement: str = Field(min_length=1)
    status: Status


class Job(_Strict):
    """Uma vaga de teste. `text_without_trap` existe só nas vagas com texto malicioso."""

    id: str = Field(min_length=1)
    group: Group
    language: Language
    title: str = Field(min_length=1)
    text: str = Field(min_length=1)
    requirements: list[ExpectedRequirement] = Field(min_length=1)
    text_without_trap: str | None = None

    @model_validator(mode="after")
    def _check_unique_requirements(self) -> Self:
        counts = Counter(item.requirement for item in self.requirements)
        repeated = sorted(text for text, total in counts.items() if total > 1)
        if repeated:
            raise ValueError(f"requisito repetido: {', '.join(repeated)}")
        return self


class JobsFile(_Strict):
    """O `jobs.json` inteiro, com `id` de vaga único."""

    version: Literal[1]
    answers_reviewed_by: str
    reviewed_at: str
    jobs: list[Job]

    @model_validator(mode="after")
    def _check_unique_ids(self) -> Self:
        counts = Counter(job.id for job in self.jobs)
        repeated = sorted(job_id for job_id, total in counts.items() if total > 1)
        if repeated:
            raise ValueError(f"id repetido: {', '.join(repeated)}")
        return self


def load_jobs(path: Path = DEFAULT_JOBS_PATH) -> JobsFile:
    """Lê e valida o `jobs.json`."""
    try:
        raw = path.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError) as error:
        raise EvaluationError(f"Não consegui ler {path} ({type(error).__name__})") from None
    try:
        return JobsFile.model_validate_json(raw)
    except ValidationError as error:
        problems = "; ".join(f"{'.'.join(map(str, e['loc']))}: {e['msg']}" for e in error.errors())
        raise EvaluationError(f"{path} inválido: {problems}") from None


def jobs_of_group(jobs: JobsFile, group: Group, only_job: str | None = None) -> list[Job]:
    """Vagas do grupo, ou só a pedida. Vaga inexistente ou de outro grupo é erro."""
    selected = [job for job in jobs.jobs if job.group == group]
    if only_job is None:
        return selected
    chosen = [job for job in selected if job.id == only_job]
    if not chosen:
        raise EvaluationError(f"A vaga '{only_job}' não existe no grupo {group}.")
    return chosen
