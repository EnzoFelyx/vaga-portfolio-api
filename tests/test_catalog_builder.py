import pytest

from app.catalog.builder import (
    RESUME_PATHS,
    SITE_URL,
    CatalogBuildError,
    build_catalog,
    has_email_like_at_sign,
    serialize_catalog,
)
from app.catalog.schemas import Catalog, EvidenceFile, EvidenceItem, Language, LocalizedText
from tests.resume_samples import FAKE_EMAIL, RESUME_EN, RESUME_PT

BOTH: dict[Language, str] = {"pt": RESUME_PT, "en": RESUME_EN}


def _evidence(*items: EvidenceItem) -> EvidenceFile:
    return EvidenceFile(version=1, items=list(items))


def _site(item_id: str, path: str = "/sobre", text: str = "Texto") -> EvidenceItem:
    return EvidenceItem(
        id=item_id,
        path=path,
        pt=LocalizedText(title="Título", text=text),
        en=LocalizedText(title="Title", text=text),
    )


def test_site_items_get_full_url_and_both_languages() -> None:
    catalog = build_catalog(_evidence(_site("about.bio", "/sobre")), BOTH)

    item = catalog.items[0]
    assert item.source == "site"
    assert item.url == f"{SITE_URL}/sobre"
    assert item.pt is not None
    assert item.en is not None


def test_resume_items_have_one_language_and_pdf_url() -> None:
    catalog = build_catalog(_evidence(), BOTH)

    pt_items = [i for i in catalog.items if i.id.startswith("resume.pt.")]
    en_items = [i for i in catalog.items if i.id.startswith("resume.en.")]
    assert pt_items
    assert en_items
    for item in pt_items:
        assert item.source == "resume"
        assert item.url == f"{SITE_URL}{RESUME_PATHS['pt']}"
        assert item.pt is not None
        assert item.en is None
    for item in en_items:
        assert item.url == f"{SITE_URL}{RESUME_PATHS['en']}"
        assert item.en is not None
        assert item.pt is None


def test_resume_ids_use_language_and_key() -> None:
    catalog = build_catalog(_evidence(), BOTH)

    assert "resume.pt.resumo-profissional.0" in {item.id for item in catalog.items}


def test_items_are_sorted_by_id() -> None:
    catalog = build_catalog(_evidence(_site("z.last"), _site("a.first")), BOTH)

    ids = [item.id for item in catalog.items]
    assert ids == sorted(ids)
    assert ids[0] == "a.first"
    assert ids[-1] == "z.last"


@pytest.mark.parametrize(
    ("resumes", "language"),
    [
        ({}, "pt"),
        ({"pt": RESUME_PT}, "en"),
        ({"pt": "", "en": RESUME_EN}, "pt"),
        ({"pt": RESUME_PT, "en": "texto sem seções"}, "en"),
    ],
)
def test_resume_without_proofs_is_rejected(resumes: dict[Language, str], language: str) -> None:
    with pytest.raises(CatalogBuildError, match=rf"nenhuma prova.*\({language}\)"):
        build_catalog(_evidence(_site("a")), resumes)


def test_email_in_resume_text_fails_naming_the_proof_but_not_the_email() -> None:
    resume = RESUME_PT.replace("Atuei em testes", f"Contato {FAKE_EMAIL}. Atuei em testes")

    with pytest.raises(CatalogBuildError) as error:
        build_catalog(_evidence(), {"pt": resume, "en": RESUME_EN})

    assert "resume.pt.experiencia-profissional.2" in str(error.value)
    assert FAKE_EMAIL not in str(error.value)
    assert "exemplo.test" not in str(error.value)


def test_email_from_site_text_fails_naming_the_proof() -> None:
    evidence = _evidence(_site("contact.mail", text=f"Escreva para {FAKE_EMAIL} hoje"))

    with pytest.raises(CatalogBuildError) as error:
        build_catalog(evidence, BOTH)

    assert "contact.mail" in str(error.value)
    assert FAKE_EMAIL not in str(error.value)


def test_email_in_site_title_fails() -> None:
    item = EvidenceItem(
        id="t.1",
        path="/x",
        pt=LocalizedText(title=FAKE_EMAIL, text="ok"),
        en=LocalizedText(title="ok", text="ok"),
    )

    with pytest.raises(CatalogBuildError, match=r"t\.1"):
        build_catalog(_evidence(item), BOTH)


def test_email_only_in_english_text_fails() -> None:
    item = EvidenceItem(
        id="t.2",
        path="/x",
        pt=LocalizedText(title="ok", text="ok"),
        en=LocalizedText(title="ok", text=f"mail {FAKE_EMAIL}"),
    )

    with pytest.raises(CatalogBuildError, match=r"t\.2"):
        build_catalog(_evidence(item), BOTH)


@pytest.mark.parametrize(
    "text",
    [
        "fulana@exemplo.test",
        "fale com fulana@exemplo.test hoje",
        "fulana@ exemplo.test",  # PDF quebrou a linha depois do "@"
        "fulana @exemplo.test",  # espaço antes do "@"
        "fulana @ exemplo.test",
        "fulana@\nexemplo.test",
        "fulana\n@exemplo.test",
        "fulana@expo/ui",  # colado a uma letra: é e-mail, não pacote
        "@",
        "@expo/ui e fulana@exemplo.test",  # pacote não perdoa o e-mail ao lado
        "@expo.dev/ui",  # escopo com ponto: na dúvida, recusa
    ],
)
def test_email_like_text_is_rejected(text: str) -> None:
    assert has_email_like_at_sign(text)


@pytest.mark.parametrize(
    "text",
    [
        "Usei @expo/ui e @expo/vector-icons no app",
        "pacote (@expo/ui)",
        "@react-native-community/netinfo",
        "@tanstack/react-query, @shopify/flash-list",
        "sem arroba nenhuma",
    ],
)
def test_scoped_packages_are_accepted(text: str) -> None:
    assert not has_email_like_at_sign(text)


def test_scoped_package_in_a_proof_is_kept_in_the_catalog() -> None:
    catalog = build_catalog(_evidence(_site("pkg", text="Interface com @expo/ui")), BOTH)

    assert any(item.id == "pkg" for item in catalog.items)


def test_email_broken_by_the_pdf_in_the_resume_fails_without_showing_it() -> None:
    resume = RESUME_PT.replace(
        "Atuei em testes automatizados.", "Contato fulana@\nexemplo.test para testes."
    )

    with pytest.raises(CatalogBuildError) as error:
        build_catalog(_evidence(), {"pt": resume, "en": RESUME_EN})

    assert "resume.pt." in str(error.value)
    assert "fulana" not in str(error.value)
    assert "exemplo" not in str(error.value)


def test_duplicate_site_id_is_rejected() -> None:
    with pytest.raises(CatalogBuildError, match="id repetido: a"):
        build_catalog(_evidence(_site("a"), _site("a")), BOTH)


def _sample() -> Catalog:
    return build_catalog(_evidence(_site("a"), _site("b")), {"pt": RESUME_PT, "en": RESUME_EN})


def test_serialize_is_stable() -> None:
    assert serialize_catalog(_sample()) == serialize_catalog(_sample())


def test_serialize_ends_with_single_newline() -> None:
    text = serialize_catalog(_sample())

    assert text.endswith("}\n")
    assert not text.endswith("\n\n")


def test_serialize_keeps_accents_without_escape() -> None:
    text = serialize_catalog(_sample())

    assert "Experiência profissional" in text
    assert "\\u" not in text


def test_serialize_omits_none_fields() -> None:
    text = serialize_catalog(_sample())

    assert "null" not in text


def test_serialize_round_trips_through_schema() -> None:
    catalog = _sample()

    assert Catalog.model_validate_json(serialize_catalog(catalog)) == catalog


def test_serialize_empty_catalog() -> None:
    assert serialize_catalog(Catalog(version=1, items=[])) == (
        '{\n  "version": 1,\n  "items": []\n}\n'
    )
