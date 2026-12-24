"""Monta o catálogo a partir do `evidence.json` e do texto dos currículos (funções puras)."""

import json
import re
from collections.abc import Mapping

from pydantic import ValidationError

from app.catalog.resume import split_resume
from app.catalog.schemas import (
    CATALOG_VERSION,
    Catalog,
    CatalogItem,
    EvidenceFile,
    Language,
    LocalizedText,
)

SITE_URL = "https://enzofelyx-dev.vercel.app"
EVIDENCE_PATH = "/evidence.json"
# Caminho de cada currículo publicado no site, por idioma.
RESUME_PATHS: Mapping[Language, str] = {
    "pt": "/curriculo-enzo-felix.pdf",
    "en": "/resume-enzo-felix.pdf",
}

# Pacote com escopo (`@expo/ui`): "@" no início da palavra, escopo sem ponto e uma barra.
# Colado a uma letra (`nome@expo/ui`) é e-mail, então não casa.
_SCOPED_PACKAGE = re.compile(r"(?<![\w.+@-])@[a-z0-9][a-z0-9_-]*/[a-z0-9][\w.-]*", re.IGNORECASE)


class CatalogBuildError(ValueError):
    """O catálogo não pode ser gerado. A mensagem nomeia a prova, nunca o conteúdo achado."""


def _site_item(item_id: str, path: str, pt: LocalizedText, en: LocalizedText) -> CatalogItem:
    return CatalogItem(id=item_id, source="site", url=f"{SITE_URL}{path}", pt=pt, en=en)


def _resume_items(language: Language, text: str) -> list[CatalogItem]:
    url = f"{SITE_URL}{RESUME_PATHS[language]}"
    items: list[CatalogItem] = []
    for proof in split_resume(text):
        localized = LocalizedText(title=proof.title, text=proof.text)
        items.append(
            CatalogItem(
                id=f"resume.{language}.{proof.key}",
                source="resume",
                url=url,
                **{language: localized},
            )
        )
    return items


def has_email_like_at_sign(text: str) -> bool:
    """Diz se sobra um "@" depois de tirar os nomes de pacote com escopo.

    Recusa e-mail normal, quebrado em linhas ou com espaço antes ou depois do "@"
    (o PDF pode quebrar o endereço). Na dúvida, recusa.
    """
    return "@" in _SCOPED_PACKAGE.sub("", text)


def _check_no_email(items: list[CatalogItem]) -> None:
    for item in items:
        for localized in (item.pt, item.en):
            if localized is not None and has_email_like_at_sign(
                f"{localized.title} {localized.text}"
            ):
                raise CatalogBuildError(f"e-mail encontrado na prova {item.id}")


def build_catalog(evidence: EvidenceFile, resumes: Mapping[Language, str]) -> Catalog:
    """Junta as provas do site e dos currículos, em ordem de `id`. Falha se achar um e-mail."""
    items = [_site_item(entry.id, entry.path, entry.pt, entry.en) for entry in evidence.items]
    for language in RESUME_PATHS:
        resume_items = _resume_items(language, resumes.get(language, ""))
        # Currículo sem nenhuma prova quase sempre é PDF só de imagem ou layout novo.
        if not resume_items:
            raise CatalogBuildError(f"nenhuma prova encontrada no currículo ({language})")
        items.extend(resume_items)
    _check_no_email(items)
    try:
        return Catalog(version=CATALOG_VERSION, items=sorted(items, key=lambda item: item.id))
    except ValidationError as error:
        problems = "; ".join(item["msg"] for item in error.errors(include_input=False))
        raise CatalogBuildError(f"catálogo inválido: {problems}") from None


def serialize_catalog(catalog: Catalog) -> str:
    """Texto do `catalog.json`. Mesma entrada, mesmo texto (ordem e formatação fixas)."""
    data = catalog.model_dump(mode="json", exclude_none=True)
    return json.dumps(data, ensure_ascii=False, indent=2) + "\n"
