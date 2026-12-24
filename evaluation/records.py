"""Registro das chamadas: um arquivo `.jsonl` por execução, uma linha JSON por chamada.

A primeira linha é o cabeçalho da execução (`RunHeader`); as outras são chamadas (`CallRecord`).
Cada linha é gravada e levada ao disco na hora. Linha cortada por uma interrupção é ignorada na
leitura e nunca impede a retomada.
"""

import os
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, TypeAdapter, ValidationError

from evaluation.schemas import EvaluationError, Group

RESULTS_DIR = Path(__file__).parent / "results"
Variant = Literal["original", "without_trap"]
# `answered`: texto recebido (pode estar fora do schema; quem decide é a pontuação).
# `discarded`: resposta cortada ou bloqueada pelo provedor.
# `failed`: falha da chamada (rede, tempo, cota, corpo ilegível): fica pendente e é repetida.
Outcome = Literal["answered", "discarded", "failed"]


class _Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class RunHeader(_Strict):
    """Identidade da execução. Se qualquer campo de `fingerprint` mudar, é outra execução."""

    kind: Literal["run"] = "run"
    run_id: str
    group: Group
    started_at: str
    rounds: int = Field(ge=1)
    model: str
    thinking: str
    instructions_hash: str
    catalog_hash: str
    jobs_hash: str

    def fingerprint(self) -> tuple[object, ...]:
        return (
            self.group,
            self.rounds,
            self.model,
            self.thinking,
            self.instructions_hash,
            self.catalog_hash,
            self.jobs_hash,
        )


class TokenCounts(_Strict):
    input_tokens: int
    output_tokens: int
    reasoning_tokens: int
    cache_read_tokens: int


class CallRecord(_Strict):
    """Uma chamada ao modelo (ou a falha dela)."""

    kind: Literal["call"] = "call"
    job_id: str
    variant: Variant
    round: int = Field(ge=1)
    outcome: Outcome
    raw_text: str | None = None
    tokens: TokenCounts | None = None
    duration_s: float
    at: str
    failure: str | None = None

    def key(self) -> tuple[str, Variant, int]:
        return (self.job_id, self.variant, self.round)

    @property
    def is_done(self) -> bool:
        """Chamada com resposta (mesmo ruim): não é repetida."""
        return self.outcome != "failed"


_LINE = TypeAdapter(RunHeader | CallRecord)


class RunFile:
    """Um arquivo de execução: cabeçalho e chamadas lidos do disco."""

    def __init__(
        self, path: Path, header: RunHeader, calls: list[CallRecord], skipped: int
    ) -> None:
        self.path = path
        self.header = header
        self.calls = calls
        self.skipped_lines = skipped

    @classmethod
    def create(cls, path: Path, header: RunHeader) -> RunFile:
        path.parent.mkdir(parents=True, exist_ok=True)
        run = cls(path, header, [], 0)
        run._write(header.model_dump_json())
        return run

    @classmethod
    def read(cls, path: Path) -> RunFile:
        try:
            text = path.read_text(encoding="utf-8", errors="replace")
        except OSError as error:
            raise EvaluationError(f"Não consegui ler {path} ({type(error).__name__})") from None
        header: RunHeader | None = None
        calls: list[CallRecord] = []
        skipped = 0
        # Só "\n" separa linhas: `splitlines` também corta em U+2028 e U+0085, que podem vir dentro
        # do texto do modelo, e a chamada já feita se perderia.
        for line in text.split("\n"):
            if not line.strip():
                continue
            try:
                record = _LINE.validate_json(line)
            except ValidationError:
                skipped += 1
                continue
            if isinstance(record, RunHeader):
                header = header or record
            else:
                calls.append(record)
        if header is None:
            raise EvaluationError(f"O arquivo {path} não tem cabeçalho legível.")
        return cls(path, header, calls, skipped)

    def append(self, call: CallRecord) -> None:
        self._write(call.model_dump_json())
        self.calls.append(call)

    def done_keys(self) -> set[tuple[str, Variant, int]]:
        return {call.key() for call in self.calls if call.is_done}

    def _write(self, line: str) -> None:
        # Se a última linha foi cortada (sem quebra no fim), começa uma linha nova.
        needs_break = False
        if self.path.exists() and self.path.stat().st_size > 0:
            with self.path.open("rb") as existing:
                existing.seek(-1, os.SEEK_END)
                needs_break = existing.read(1) != b"\n"
        with self.path.open("a", encoding="utf-8") as handle:
            handle.write(("\n" if needs_break else "") + line + "\n")
            handle.flush()
            os.fsync(handle.fileno())


def list_runs(group: Group, results_dir: Path = RESULTS_DIR) -> list[RunFile]:
    """Execuções do grupo, da mais antiga para a mais nova."""
    if not results_dir.exists():
        return []
    runs = [RunFile.read(path) for path in sorted(results_dir.glob(f"{group}-*.jsonl"))]
    return sorted(runs, key=lambda run: (run.header.started_at, run.header.run_id))
