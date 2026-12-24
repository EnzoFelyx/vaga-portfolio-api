"""Gera `app/catalog/catalog.json` a partir das fontes.

Uso (da raiz do projeto):
    uv run python -m scripts.generate_catalog                    # baixa do site
    uv run python -m scripts.generate_catalog --sources .fontes  # lê arquivos de uma pasta
"""

import argparse
import sys
from pathlib import Path

from app.catalog.builder import CatalogBuildError, serialize_catalog
from app.catalog.loader import DEFAULT_CATALOG_PATH
from scripts.sources import SourceError, build_from_folder, build_from_site


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Gera o catálogo de provas.")
    parser.add_argument(
        "--sources",
        type=Path,
        help="pasta com evidence.json e os dois PDFs (sem isso, baixa do site)",
    )
    parser.add_argument("--output", type=Path, default=DEFAULT_CATALOG_PATH)
    args = parser.parse_args(argv)

    try:
        catalog = build_from_folder(args.sources) if args.sources else build_from_site()
    except (SourceError, CatalogBuildError) as error:
        sys.stderr.write(f"Erro: {error}\n")
        return 1
    try:
        args.output.write_text(serialize_catalog(catalog), encoding="utf-8")
    except OSError as error:
        sys.stderr.write(f"Erro: não consegui gravar {args.output} ({type(error).__name__})\n")
        return 1
    sys.stdout.write(f"{len(catalog.items)} provas gravadas em {args.output}\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
