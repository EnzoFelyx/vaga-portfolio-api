"""Compara o catálogo guardado com o gerado das fontes atuais (função pura)."""

from dataclasses import dataclass

from app.catalog.schemas import Catalog


@dataclass(frozen=True)
class CatalogDiff:
    """Diferenças por `id`: provas que sumiram das fontes, mudaram ou apareceram."""

    removed: tuple[str, ...]
    changed: tuple[str, ...]
    added: tuple[str, ...]

    @property
    def is_empty(self) -> bool:
        return not (self.removed or self.changed or self.added)

    def describe(self) -> str:
        """Lista legível para o aviso semanal."""
        lines = [f"sumiu: {item_id}" for item_id in self.removed]
        lines += [f"mudou: {item_id}" for item_id in self.changed]
        lines += [f"novo: {item_id}" for item_id in self.added]
        return "\n".join(lines)


def diff_catalogs(committed: Catalog, current: Catalog) -> CatalogDiff:
    """Compara o catálogo do repositório (`committed`) com o das fontes atuais (`current`)."""
    before = {item.id: item for item in committed.items}
    after = {item.id: item for item in current.items}
    return CatalogDiff(
        removed=tuple(sorted(before.keys() - after.keys())),
        changed=tuple(sorted(i for i in before.keys() & after.keys() if before[i] != after[i])),
        added=tuple(sorted(after.keys() - before.keys())),
    )
