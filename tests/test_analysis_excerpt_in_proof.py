import pytest

from app.analysis.verify import excerpt_is_in_proof
from app.catalog.schemas import CatalogItem, LocalizedText

ITEM = CatalogItem(
    id="p",
    source="site",
    url="https://site.example/p",
    pt=LocalizedText(title="App de Pagamentos", text="Construí uma API em Python."),
    en=LocalizedText(title="Payments App", text="Built an API in Python."),
)
ONLY_PT = CatalogItem(
    id="so-pt",
    source="resume",
    url="https://site.example/c",
    pt=LocalizedText(title="Currículo", text="Experiência com Docker."),
)


@pytest.mark.parametrize("excerpt", ["App de Pagamentos", "Pagamentos", "API em Python"])
def test_trecho_no_titulo_ou_no_texto_esta_na_prova(excerpt: str) -> None:
    assert excerpt_is_in_proof(excerpt, ITEM, "pt") is True


def test_trecho_que_atravessa_titulo_e_texto_nao_esta_na_prova() -> None:
    assert excerpt_is_in_proof("Pagamentos Construí", ITEM, "pt") is False


def test_trecho_inexistente_nao_esta_na_prova() -> None:
    assert excerpt_is_in_proof("Rust", ITEM, "pt") is False


def test_trecho_no_meio_de_uma_palavra_nao_conta() -> None:
    assert excerpt_is_in_proof("Pytho", ITEM, "pt") is False


def test_normaliza_espacos_e_quebras_de_linha_do_trecho() -> None:
    assert excerpt_is_in_proof("API   em\nPython", ITEM, "pt") is True


def test_usa_so_o_idioma_pedido() -> None:
    assert excerpt_is_in_proof("Built an API", ITEM, "pt") is False
    assert excerpt_is_in_proof("Built an API", ITEM, "en") is True


def test_prova_sem_o_idioma_pedido_nunca_confere() -> None:
    assert excerpt_is_in_proof("Docker", ONLY_PT, "pt") is True
    assert excerpt_is_in_proof("Docker", ONLY_PT, "en") is False
