import pytest

from app.catalog.compare import CatalogDiff, diff_catalogs
from app.catalog.loader import load_catalog
from app.catalog.schemas import Catalog, CatalogItem, LocalizedText


@pytest.fixture(scope="module")
def committed() -> Catalog:
    return load_catalog()


def _with(committed: Catalog, items: list[CatalogItem]) -> Catalog:
    return Catalog(version=1, items=items)


def test_equal_catalogs_give_empty_diff(committed: Catalog) -> None:
    diff = diff_catalogs(committed, Catalog(version=1, items=list(committed.items)))

    assert diff.is_empty
    assert diff.describe() == ""


def test_item_order_does_not_matter(committed: Catalog) -> None:
    reversed_catalog = Catalog(version=1, items=list(reversed(committed.items)))

    assert diff_catalogs(committed, reversed_catalog).is_empty


def test_removed_item_is_reported(committed: Catalog) -> None:
    gone = committed.items[3]
    current = _with(committed, [i for i in committed.items if i.id != gone.id])

    diff = diff_catalogs(committed, current)

    assert diff.removed == (gone.id,)
    assert diff.changed == ()
    assert diff.added == ()
    assert not diff.is_empty
    assert diff.describe() == f"sumiu: {gone.id}"


def test_changed_text_is_reported(committed: Catalog) -> None:
    original = next(i for i in committed.items if i.pt is not None)
    assert original.pt is not None
    edited = original.model_copy(
        update={"pt": LocalizedText(title=original.pt.title, text=original.pt.text + " Novo.")}
    )
    current = _with(committed, [edited if i.id == original.id else i for i in committed.items])

    diff = diff_catalogs(committed, current)

    assert diff == CatalogDiff(removed=(), changed=(original.id,), added=())
    assert diff.describe() == f"mudou: {original.id}"


def test_changed_url_is_reported(committed: Catalog) -> None:
    original = committed.items[0]
    edited = original.model_copy(update={"url": "https://outro.example/x"})
    current = _with(committed, [edited, *committed.items[1:]])

    assert diff_catalogs(committed, current).changed == (original.id,)


def test_new_item_is_reported(committed: Catalog) -> None:
    extra = CatalogItem(
        id="zz.new",
        source="site",
        url="https://site.example/novo",
        pt=LocalizedText(title="Novo", text="Texto novo"),
    )
    current = _with(committed, [*committed.items, extra])

    diff = diff_catalogs(committed, current)

    assert diff.added == ("zz.new",)
    assert diff.describe() == "novo: zz.new"


def test_describe_lists_removed_then_changed_then_added_sorted(committed: Catalog) -> None:
    first, second, third = committed.items[0], committed.items[1], committed.items[2]
    edited = second.model_copy(update={"url": "https://outro.example/x"})
    extra = CatalogItem(
        id="zz.new",
        source="site",
        url="https://site.example/n",
        pt=LocalizedText(title="a", text="b"),
    )
    current = _with(committed, [edited, *committed.items[3:], extra])

    diff = diff_catalogs(committed, current)

    assert diff.removed == tuple(sorted([first.id, third.id]))
    assert diff.describe().splitlines() == [
        *(f"sumiu: {i}" for i in sorted([first.id, third.id])),
        f"mudou: {second.id}",
        "novo: zz.new",
    ]


def test_empty_committed_with_items_current_reports_all_as_added(committed: Catalog) -> None:
    diff = diff_catalogs(Catalog(version=1, items=[]), committed)

    assert len(diff.added) == len(committed.items)
    assert diff.removed == ()


def test_both_empty_gives_empty_diff() -> None:
    empty = Catalog(version=1, items=[])

    assert diff_catalogs(empty, empty).is_empty
