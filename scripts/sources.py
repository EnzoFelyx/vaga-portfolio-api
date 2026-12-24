"""Lê as fontes do catálogo (site ou pasta local) e monta o catálogo. Só para desenvolvimento."""

import io
import urllib.request
from collections.abc import Callable
from pathlib import Path

from pydantic import ValidationError
from pypdf import PdfReader

from app.catalog.builder import (
    EVIDENCE_PATH,
    RESUME_PATHS,
    SITE_URL,
    build_catalog,
)
from app.catalog.schemas import Catalog, EvidenceFile, Language

REQUEST_TIMEOUT_SECONDS = 30
# Tamanho máximo aceito por fonte, para não encher a memória com um endereço errado.
MAX_SOURCE_BYTES = 5_000_000


# Lê uma fonte pelo caminho do site (`/evidence.json`) e devolve os bytes.
Reader = Callable[[str], bytes]


class SourceError(RuntimeError):
    """Uma fonte está ausente ou não tem o formato esperado."""


def _file_name(path: str) -> str:
    return path.rsplit("/", 1)[-1]


def _download(path: str) -> bytes:
    url = f"{SITE_URL}{path}"
    try:
        # A URL vem de constante https do próprio módulo, nunca de entrada externa.
        with urllib.request.urlopen(url, timeout=REQUEST_TIMEOUT_SECONDS) as response:  # noqa: S310
            data: bytes = response.read(MAX_SOURCE_BYTES + 1)
    except OSError as error:
        raise SourceError(f"Não consegui baixar {url} ({type(error).__name__})") from None
    if len(data) > MAX_SOURCE_BYTES:
        raise SourceError(f"Fonte grande demais: {url}")
    return data


def _read_file(folder: Path, path: str) -> bytes:
    file = folder / _file_name(path)
    try:
        return file.read_bytes()
    except OSError:
        raise SourceError(f"Fonte ausente: {file}") from None


def pdf_text(data: bytes, name: str) -> str:
    """Texto de todas as páginas de um PDF."""
    try:
        reader = PdfReader(io.BytesIO(data))
        return "\n".join(page.extract_text() for page in reader.pages)
    except Exception:  # o pypdf pode lançar vários tipos com PDF defeituoso
        # Sem `from`: a mensagem original do pypdf pode conter pedaços do conteúdo.
        raise SourceError(f"{name} não é um PDF legível") from None


def _parse_evidence(data: bytes) -> EvidenceFile:
    try:
        return EvidenceFile.model_validate_json(data)
    except ValidationError as error:
        problems = "; ".join(
            f"{'.'.join(str(part) for part in item['loc'])}: {item['msg']}"
            for item in error.errors(include_input=False)[:3]
        )
        raise SourceError(f"{_file_name(EVIDENCE_PATH)} inválido: {problems}") from None


def _build(read: Reader) -> Catalog:
    evidence = _parse_evidence(read(EVIDENCE_PATH))
    resumes: dict[Language, str] = {
        language: pdf_text(read(path), _file_name(path)) for language, path in RESUME_PATHS.items()
    }
    return build_catalog(evidence, resumes)


def build_from_folder(folder: Path) -> Catalog:
    """Monta o catálogo com os arquivos de uma pasta (os mesmos nomes do site)."""
    return _build(lambda path: _read_file(folder, path))


def build_from_site() -> Catalog:
    """Monta o catálogo baixando as fontes do site publicado."""
    return _build(_download)
