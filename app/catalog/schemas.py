"""Schemas do `evidence.json` do site e do catálogo de provas da API."""

from collections import Counter
from typing import Literal, Self
from urllib.parse import urlsplit

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

# Versão do formato do catálogo. O `evidence.json` e o catálogo só aceitam a versão 1
# (`Literal[1]` nos schemas): outra versão é recusada.
CATALOG_VERSION = 1

Language = Literal["pt", "en"]
Source = Literal["site", "resume"]


class _Strict(BaseModel):
    """Base dos schemas: campo desconhecido é erro e o valor não muda depois de criado."""

    model_config = ConfigDict(extra="forbid", frozen=True)


class LocalizedText(_Strict):
    """Título e texto de uma prova num idioma."""

    title: str = Field(min_length=1)
    text: str = Field(min_length=1)


class EvidenceItem(_Strict):
    """Um item do `evidence.json`: a página (`path`) e o texto nos dois idiomas."""

    id: str = Field(min_length=1)
    path: str
    pt: LocalizedText
    en: LocalizedText

    @field_validator("path")
    @classmethod
    def _check_path(cls, value: str) -> str:
        if not value.startswith("/"):
            raise ValueError("path deve começar com '/'")
        return value


class EvidenceFile(_Strict):
    """O `evidence.json` gerado pelo site."""

    version: Literal[1]
    items: list[EvidenceItem]


class CatalogItem(_Strict):
    """Uma prova do catálogo. Itens do currículo existem num idioma só."""

    id: str = Field(min_length=1)
    source: Source
    url: str
    pt: LocalizedText | None = None
    en: LocalizedText | None = None

    @field_validator("url")
    @classmethod
    def _check_url(cls, value: str) -> str:
        parts = urlsplit(value)
        if parts.scheme not in ("http", "https") or not parts.netloc:
            raise ValueError("url deve ser completa (http ou https, com domínio)")
        return value

    @model_validator(mode="after")
    def _check_has_language(self) -> Self:
        if self.pt is None and self.en is None:
            raise ValueError("a prova precisa ter ao menos um idioma (pt ou en)")
        return self


class Catalog(_Strict):
    """O catálogo inteiro: lista de provas com `id` único."""

    version: Literal[1]
    items: list[CatalogItem]

    @model_validator(mode="after")
    def _check_unique_ids(self) -> Self:
        counts = Counter(item.id for item in self.items)
        repeated = sorted(item_id for item_id, total in counts.items() if total > 1)
        if repeated:
            raise ValueError(f"id repetido: {', '.join(repeated)}")
        return self
