"""Conferência semanal: o catálogo do repositório contra as fontes publicadas no site.

Fica fora do `pytest` comum (marcador `network`). Rode com `uv run pytest -m network`.
"""

import pytest

from app.catalog.compare import diff_catalogs
from app.catalog.loader import load_catalog
from scripts.sources import SourceError, build_from_site


@pytest.mark.network
def test_committed_catalog_matches_published_sources() -> None:
    try:
        current = build_from_site()
    except SourceError as error:
        # Distingue "o site não respondeu" de "uma prova mudou".
        pytest.fail(f"Fonte indisponível, nada foi comparado: {error}")

    diff = diff_catalogs(load_catalog(), current)

    assert diff.is_empty, f"O catálogo está diferente do site:\n{diff.describe()}"
