"""Confere o trecho citado pelo modelo na prova do catálogo (função pura)."""

import unicodedata

from app.analysis.model_client import ModelRequirement, ModelResponse
from app.analysis.schemas import RequirementResult
from app.catalog.schemas import Catalog, CatalogItem, Language


def _normalize(text: str) -> str:
    """Troca espaços e quebras de linha por um espaço só e unifica a forma do Unicode (NFC).

    O NFC evita que "é" decomposto (e + acento) seja diferente de "é" inteiro.
    """
    return " ".join(unicodedata.normalize("NFC", text).split())


def _is_word_char(char: str) -> bool:
    """Letra, número ou sublinhado. Hífen e pontuação não fazem parte da palavra."""
    return char.isalnum() or char == "_"


def _contains_whole_words(haystack: str, needle: str) -> bool:
    """`needle` está em `haystack` sem começar nem terminar no meio de uma palavra."""
    start = haystack.find(needle)
    while start != -1:
        end = start + len(needle)
        starts_clean = not (
            _is_word_char(needle[0]) and start > 0 and _is_word_char(haystack[start - 1])
        )
        ends_clean = not (
            _is_word_char(needle[-1]) and end < len(haystack) and _is_word_char(haystack[end])
        )
        if starts_clean and ends_clean:
            return True
        start = haystack.find(needle, start + 1)
    return False


def excerpt_is_in_proof(excerpt: str, item: CatalogItem, language: Language) -> bool:
    """O trecho está no título ou no texto da prova, nunca atravessando os dois."""
    excerpt = _normalize(excerpt)
    localized = item.pt if language == "pt" else item.en
    if localized is None:
        return False
    return any(
        _contains_whole_words(_normalize(field), excerpt)
        for field in (localized.title, localized.text)
    )


def _not_found(requirement: ModelRequirement) -> RequirementResult:
    return RequirementResult(requirement=requirement.requirement, status="not_found")


def _verify_one(
    requirement: ModelRequirement, items: dict[str, CatalogItem], language: Language
) -> RequirementResult:
    if requirement.status == "not_found" or requirement.evidence_id is None:
        return _not_found(requirement)
    item = items.get(requirement.evidence_id)
    excerpt = _normalize(requirement.excerpt or "")
    # Trecho sem nenhuma letra ou número (vazio, ou só pontuação) não prova nada.
    if item is None or not any(char.isalnum() for char in excerpt):
        return _not_found(requirement)
    if not excerpt_is_in_proof(excerpt, item, language):
        return _not_found(requirement)
    # O link vem sempre do catálogo, nunca do modelo.
    return RequirementResult(
        requirement=requirement.requirement,
        status=requirement.status,
        excerpt=excerpt,
        url=item.url,
    )


def verify_requirements(
    response: ModelResponse, catalog: Catalog, language: Language
) -> list[RequirementResult]:
    """Mantém `meets` e `partial` só com trecho na prova citada; o resto vira `not_found`."""
    items = {item.id: item for item in catalog.items}
    return [_verify_one(requirement, items, language) for requirement in response.requirements]
