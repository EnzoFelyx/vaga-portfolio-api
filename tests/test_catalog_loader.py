import json
from pathlib import Path
from typing import Any

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.catalog.builder import has_email_like_at_sign
from app.catalog.loader import DEFAULT_CATALOG_PATH, CatalogDep, CatalogError, load_catalog
from app.catalog.schemas import Catalog
from app.config import Settings
from app.main import create_app

TEXT = {"title": "Título", "text": "Texto"}
SETTINGS = Settings(allowed_origin="https://site.example")


def _item(item_id: str = "a", **changes: Any) -> dict[str, Any]:
    return {
        "id": item_id,
        "source": "site",
        "url": "https://site.example/a",
        "pt": TEXT,
    } | changes


def _write(tmp_path: Path, data: object) -> Path:
    path = tmp_path / "catalog.json"
    path.write_text(json.dumps(data), encoding="utf-8")
    return path


def test_loads_valid_catalog(tmp_path: Path) -> None:
    path = _write(tmp_path, {"version": 1, "items": [_item("a"), _item("b")]})

    catalog = load_catalog(path)

    assert [item.id for item in catalog.items] == ["a", "b"]


def test_loads_empty_catalog(tmp_path: Path) -> None:
    assert load_catalog(_write(tmp_path, {"version": 1, "items": []})).items == []


def test_missing_file_says_ausente(tmp_path: Path) -> None:
    with pytest.raises(CatalogError, match="ausente"):
        load_catalog(tmp_path / "nao-existe.json")


@pytest.mark.parametrize("content", ["{ isso não é json", "", "[1, 2"])
def test_corrupted_json_says_corrompido(tmp_path: Path, content: str) -> None:
    path = tmp_path / "catalog.json"
    path.write_text(content, encoding="utf-8")

    with pytest.raises(CatalogError, match="corrompido"):
        load_catalog(path)


def test_item_without_language_is_invalid(tmp_path: Path) -> None:
    item = _item()
    del item["pt"]

    with pytest.raises(CatalogError, match=r"inválido.*ao menos um idioma"):
        load_catalog(_write(tmp_path, {"version": 1, "items": [item]}))


def test_wrong_version_is_invalid(tmp_path: Path) -> None:
    with pytest.raises(CatalogError, match=r"inválido.*version"):
        load_catalog(_write(tmp_path, {"version": 2, "items": []}))


@pytest.mark.parametrize("data", [[], "texto", 1, None])
def test_json_with_wrong_shape_is_invalid(tmp_path: Path, data: object) -> None:
    with pytest.raises(CatalogError, match="inválido"):
        load_catalog(_write(tmp_path, data))


def test_repeated_id_is_refused_and_named(tmp_path: Path) -> None:
    path = _write(tmp_path, {"version": 1, "items": [_item("dup"), _item("dup")]})

    with pytest.raises(CatalogError, match="id repetido: dup"):
        load_catalog(path)


def test_many_problems_are_summarized(tmp_path: Path) -> None:
    items = [_item(f"i{n}", url="relativa") for n in range(8)]

    with pytest.raises(CatalogError, match="e mais 3"):
        load_catalog(_write(tmp_path, {"version": 1, "items": items}))


def test_non_utf8_file_is_unreadable(tmp_path: Path) -> None:
    path = tmp_path / "catalog.json"
    path.write_bytes(b'{"version": 1, "items": [], "x": "\xff\xfe"}')

    with pytest.raises(CatalogError, match="ilegível"):
        load_catalog(path)


def test_directory_instead_of_file_is_unreadable(tmp_path: Path) -> None:
    with pytest.raises(CatalogError, match="ilegível"):
        load_catalog(tmp_path)


@pytest.fixture(scope="module")
def real_catalog() -> Catalog:
    return load_catalog(DEFAULT_CATALOG_PATH)


def test_real_catalog_has_site_and_both_resumes_with_unique_ids(real_catalog: Catalog) -> None:
    ids = [item.id for item in real_catalog.items]

    assert any(item.source == "site" for item in real_catalog.items)
    assert any(item.id.startswith("resume.pt.") for item in real_catalog.items)
    assert any(item.id.startswith("resume.en.") for item in real_catalog.items)
    assert len(ids) == len(set(ids))
    assert all(
        item.source == "resume" for item in real_catalog.items if item.id.startswith("resume.")
    )


def test_real_catalog_has_no_email_in_any_field() -> None:
    raw = DEFAULT_CATALOG_PATH.read_text(encoding="utf-8")

    assert not has_email_like_at_sign(raw)


def test_real_catalog_site_items_have_both_languages_and_resume_one(
    real_catalog: Catalog,
) -> None:
    for item in real_catalog.items:
        if item.source == "site":
            assert item.pt is not None
            assert item.en is not None
        else:
            assert (item.pt is None) != (item.en is None)


@pytest.mark.parametrize("problem", ["missing", "corrupted", "duplicated"])
def test_create_app_refuses_to_start_with_bad_catalog(tmp_path: Path, problem: str) -> None:
    if problem == "missing":
        path = tmp_path / "nao-existe.json"
    elif problem == "corrupted":
        path = tmp_path / "catalog.json"
        path.write_text("{ quebrado", encoding="utf-8")
    else:
        path = _write(tmp_path, {"version": 1, "items": [_item("x"), _item("x")]})

    with pytest.raises(CatalogError):
        create_app(SETTINGS, catalog_path=path)


def test_create_app_starts_with_default_catalog() -> None:
    app = create_app(SETTINGS)

    assert app.state.catalog.items == load_catalog().items


def test_catalog_dependency_delivers_app_state_catalog(tmp_path: Path) -> None:
    path = _write(tmp_path, {"version": 1, "items": [_item("only")]})
    app: FastAPI = create_app(SETTINGS, catalog_path=path)

    @app.get("/_test/catalog")
    def read_catalog(catalog: CatalogDep) -> dict[str, list[str]]:
        assert catalog is app.state.catalog
        return {"ids": [item.id for item in catalog.items]}

    response = TestClient(app).get("/_test/catalog")

    assert response.status_code == 200
    assert response.json() == {"ids": ["only"]}
