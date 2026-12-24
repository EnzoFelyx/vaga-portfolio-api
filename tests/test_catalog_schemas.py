from typing import Any

import pytest
from pydantic import ValidationError

from app.catalog.schemas import Catalog, CatalogItem, EvidenceFile, EvidenceItem

TEXT = {"title": "Título", "text": "Texto"}
URL = "https://site.example/sobre"


def _evidence_item(**changes: Any) -> dict[str, Any]:
    return {"id": "a", "path": "/sobre", "pt": TEXT, "en": TEXT} | changes


def _catalog_item(**changes: Any) -> dict[str, Any]:
    return {"id": "a", "source": "site", "url": URL, "pt": TEXT, "en": TEXT} | changes


def test_evidence_file_accepts_valid_data() -> None:
    parsed = EvidenceFile.model_validate({"version": 1, "items": [_evidence_item()]})

    assert parsed.items[0].path == "/sobre"


def test_evidence_file_accepts_empty_items() -> None:
    assert EvidenceFile.model_validate({"version": 1, "items": []}).items == []


@pytest.mark.parametrize("version", [0, 2, "1", None])
def test_evidence_file_rejects_other_versions(version: object) -> None:
    with pytest.raises(ValidationError):
        EvidenceFile.model_validate({"version": version, "items": []})


def test_evidence_file_rejects_extra_field() -> None:
    with pytest.raises(ValidationError, match="extra"):
        EvidenceFile.model_validate({"version": 1, "items": [], "extra": 1})


def test_evidence_item_rejects_extra_field() -> None:
    with pytest.raises(ValidationError):
        EvidenceItem.model_validate(_evidence_item(extra="x"))


@pytest.mark.parametrize("path", ["sobre", "", "https://site.example/sobre", "./sobre"])
def test_evidence_item_path_must_start_with_slash(path: str) -> None:
    with pytest.raises(ValidationError, match="começar com"):
        EvidenceItem.model_validate(_evidence_item(path=path))


def test_catalog_accepts_valid_data() -> None:
    catalog = Catalog.model_validate({"version": 1, "items": [_catalog_item()]})

    assert catalog.items[0].id == "a"


def test_catalog_rejects_repeated_id_and_names_it() -> None:
    items = [_catalog_item(id="x"), _catalog_item(id="y"), _catalog_item(id="x")]

    with pytest.raises(ValidationError, match="id repetido: x"):
        Catalog.model_validate({"version": 1, "items": items})


def test_catalog_names_every_repeated_id() -> None:
    items = [_catalog_item(id=i) for i in ("b", "a", "b", "a")]

    with pytest.raises(ValidationError, match="id repetido: a, b"):
        Catalog.model_validate({"version": 1, "items": items})


def test_catalog_rejects_wrong_version() -> None:
    with pytest.raises(ValidationError):
        Catalog.model_validate({"version": 2, "items": []})


@pytest.mark.parametrize("source", ["resume", "site"])
def test_catalog_item_accepts_known_sources(source: str) -> None:
    assert CatalogItem.model_validate(_catalog_item(source=source)).source == source


@pytest.mark.parametrize("source", ["linkedin", "", "Site", None])
def test_catalog_item_rejects_unknown_source(source: object) -> None:
    with pytest.raises(ValidationError):
        CatalogItem.model_validate(_catalog_item(source=source))


@pytest.mark.parametrize(
    "url",
    [
        "/sobre",
        "site.example/sobre",
        "ftp://site.example/a",
        "javascript:alert(1)",
        "https://",
        "http:///sobre",
        "",
    ],
)
def test_catalog_item_rejects_incomplete_or_non_http_url(url: str) -> None:
    with pytest.raises(ValidationError, match="url deve ser completa"):
        CatalogItem.model_validate(_catalog_item(url=url))


@pytest.mark.parametrize("url", ["http://site.example/a", "https://site.example/a.pdf?x=1#y"])
def test_catalog_item_accepts_http_and_https_urls(url: str) -> None:
    assert CatalogItem.model_validate(_catalog_item(url=url)).url == url


@pytest.mark.parametrize("field", ["title", "text"])
def test_localized_text_rejects_empty_fields(field: str) -> None:
    with pytest.raises(ValidationError):
        CatalogItem.model_validate(_catalog_item(pt=TEXT | {field: ""}))


@pytest.mark.parametrize("language", ["pt", "en"])
def test_catalog_item_with_only_one_language_is_valid(language: str) -> None:
    data = _catalog_item()
    other = "en" if language == "pt" else "pt"
    del data[other]

    item = CatalogItem.model_validate(data)

    assert getattr(item, language) is not None
    assert getattr(item, other) is None


def test_catalog_item_without_any_language_is_invalid() -> None:
    data = _catalog_item()
    del data["pt"], data["en"]

    with pytest.raises(ValidationError, match="ao menos um idioma"):
        CatalogItem.model_validate(data)


def test_catalog_item_rejects_empty_id_and_extra_field() -> None:
    with pytest.raises(ValidationError):
        CatalogItem.model_validate(_catalog_item(id=""))
    with pytest.raises(ValidationError):
        CatalogItem.model_validate(_catalog_item(extra=1))


def test_catalog_item_is_immutable() -> None:
    item = CatalogItem.model_validate(_catalog_item())

    with pytest.raises(ValidationError):
        item.__setattr__("id", "outro")
