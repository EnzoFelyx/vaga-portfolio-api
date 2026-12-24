"""Liga o texto do requisito do modelo ao do gabarito.

Primeiro por texto normalizado (maiúsculas, espaços, Unicode e pontuação nas pontas). O que não
casar é ligado à mão em `evaluation/links.json`, por vaga, sem mostrar o status (para a ligação
não ser influenciada pelo resultado). O arquivo só cresce: gerar de novo nunca apaga ligação feita.

Formato: `{"<id da vaga>": {"<texto do modelo>": ["<requisito do gabarito>", ...] | null}}`.
`null` é ligação pendente; lista vazia é "requisito a mais" (não existe no gabarito).
"""

import json
import unicodedata
from dataclasses import dataclass
from pathlib import Path
from typing import Literal

from pydantic import TypeAdapter, ValidationError

from evaluation.schemas import EVALUATION_DIR, EvaluationError, Job

DEFAULT_LINKS_PATH = EVALUATION_DIR / "links.json"
Links = dict[str, dict[str, list[str] | None]]
_LINKS = TypeAdapter(Links)
LinkKind = Literal["auto", "manual", "extra", "pending"]


def normalize_text(text: str) -> str:
    """Maiúsculas, espaços únicos, Unicode unificado e sem pontuação nas pontas."""
    value = " ".join(unicodedata.normalize("NFKC", text).upper().split())

    def _is_edge(char: str) -> bool:
        return char.isspace() or unicodedata.category(char).startswith("P")

    start, end = 0, len(value)
    while start < end and _is_edge(value[start]):
        start += 1
    while end > start and _is_edge(value[end - 1]):
        end -= 1
    return value[start:end]


def load_links(path: Path = DEFAULT_LINKS_PATH) -> Links:
    """Lê o `links.json`. Arquivo ausente vale como vazio; inválido é erro."""
    if not path.exists():
        return {}
    try:
        return _LINKS.validate_json(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, ValidationError) as error:
        raise EvaluationError(f"{path} inválido ({type(error).__name__}).") from None


@dataclass(frozen=True)
class Link:
    kind: LinkKind
    targets: tuple[int, ...] = ()


class LinkResolver:
    """Resolve os textos do modelo de uma vaga."""

    def __init__(self, job: Job, links: dict[str, list[str] | None]) -> None:
        self._exact = {
            normalize_text(item.requirement): i for i, item in enumerate(job.requirements)
        }
        self._manual: dict[str, tuple[int, ...] | None] = {}
        for text, targets in links.items():
            if targets is None:
                self._manual[normalize_text(text)] = None
                continue
            indexes: list[int] = []
            for target in targets:
                index = self._exact.get(normalize_text(target))
                if index is None:
                    raise EvaluationError(
                        f"links.json: na vaga '{job.id}', '{target}' não está no gabarito."
                    )
                indexes.append(index)
            self._manual[normalize_text(text)] = tuple(indexes)

    def resolve(self, model_text: str) -> Link:
        key = normalize_text(model_text)
        if key in self._exact:
            return Link("auto", (self._exact[key],))
        if key not in self._manual or self._manual[key] is None:
            return Link("pending")
        targets = self._manual[key] or ()
        return Link("manual" if targets else "extra", targets)


def make_resolvers(jobs: list[Job], links: Links) -> dict[str, LinkResolver]:
    """Um resolvedor por vaga (passe todas as do `jobs.json`). Vaga desconhecida no `links.json`
    é erro, provável erro de digitação."""
    unknown = sorted(set(links) - {job.id for job in jobs})
    if unknown:
        raise EvaluationError(f"links.json cita vaga que não existe: {', '.join(unknown)}")
    return {job.id: LinkResolver(job, links.get(job.id, {})) for job in jobs}


def add_pending_links(path: Path, pending: dict[str, list[str]]) -> int:
    """Acrescenta ao `links.json` os textos sem ligação, como `null`. Nunca remove nem muda o que
    já está lá. Devolve quantos acrescentou."""
    current = load_links(path)
    added = 0
    for job_id, texts in pending.items():
        entries = current.setdefault(job_id, {})
        known = {normalize_text(text) for text in entries}
        for text in texts:
            if normalize_text(text) not in known:
                entries[text] = None
                known.add(normalize_text(text))
                added += 1
    if added:
        path.write_text(json.dumps(current, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return added
