"""Carrega e valida o catálogo uma vez, ao ligar a API."""

from pathlib import Path
from typing import Annotated

from fastapi import Depends, Request
from pydantic import ValidationError

from app.catalog.schemas import Catalog

DEFAULT_CATALOG_PATH = Path(__file__).parent / "catalog.json"
# Quantos problemas do schema cabem na mensagem de erro.
MAX_REPORTED_PROBLEMS = 5


class CatalogError(RuntimeError):
    """Catálogo ausente, corrompido ou inválido. A mensagem diz qual é o problema."""


def _describe(error: ValidationError) -> str:
    problems = [
        f"{'.'.join(str(part) for part in item['loc']) or 'catálogo'}: {item['msg']}"
        for item in error.errors(include_input=False)
    ]
    shown = problems[:MAX_REPORTED_PROBLEMS]
    extra = len(problems) - len(shown)
    return "; ".join(shown) + (f"; e mais {extra}" if extra > 0 else "")


def load_catalog(path: Path = DEFAULT_CATALOG_PATH) -> Catalog:
    """Lê e valida o catálogo. Recusa arquivo ausente, corrompido, inválido ou com `id` repetido."""
    try:
        raw = path.read_text(encoding="utf-8")
    except FileNotFoundError:
        raise CatalogError(f"Catálogo ausente: {path}") from None
    except (OSError, UnicodeDecodeError) as error:
        raise CatalogError(f"Catálogo ilegível: {path} ({type(error).__name__})") from None
    try:
        return Catalog.model_validate_json(raw)
    except ValidationError as error:
        # JSON malformado e JSON fora do schema chegam aqui; o primeiro é `json_invalid`.
        if any(item["type"] == "json_invalid" for item in error.errors()):
            raise CatalogError(f"Catálogo corrompido (JSON inválido): {path}") from None
        raise CatalogError(f"Catálogo inválido: {_describe(error)}") from None


def get_catalog(request: Request) -> Catalog:
    """Dependência do FastAPI: entrega o catálogo carregado na partida."""
    catalog: Catalog = request.app.state.catalog
    return catalog


CatalogDep = Annotated[Catalog, Depends(get_catalog)]
