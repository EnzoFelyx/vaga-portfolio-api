import json
import unicodedata
from pathlib import Path

import pytest

from evaluation.linking import (
    LinkResolver,
    add_pending_links,
    load_links,
    make_resolvers,
    normalize_text,
)
from evaluation.schemas import EvaluationError
from tests.evaluation_support import make_jobs

JOB_A = make_jobs().jobs[0]


def _write(path: Path, data: object) -> None:
    path.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("python", "PYTHON"),
        ("  Node   JS \n ", "NODE JS"),
        ("Inglês", "INGLÊS"),
        (".Python.", "PYTHON"),
        ("Python:", "PYTHON"),
        ("- Python -", "PYTHON"),
        ("CI/CD", "CI/CD"),
        ("Node.js", "NODE.JS"),
        ("C++", "C++"),
        ("C++.", "C++"),
        ("...", ""),
        ("", ""),
    ],
)
def test_normalize_text(text: str, expected: str) -> None:
    assert normalize_text(text) == expected


def test_normalize_text_trata_acento_composto_e_decomposto_igual() -> None:
    composed = unicodedata.normalize("NFC", "Inglês")
    decomposed = unicodedata.normalize("NFD", "Inglês")

    assert composed != decomposed
    assert normalize_text(composed) == normalize_text(decomposed)


def test_ligacao_automatica_por_texto_normalizado() -> None:
    link = LinkResolver(JOB_A, {}).resolve("  react. ")

    assert (link.kind, link.targets) == ("auto", (1,))


def test_ligacao_manual_aponta_para_o_requisito_do_gabarito() -> None:
    resolver = LinkResolver(JOB_A, {"Python e React": ["Python", "React"]})

    link = resolver.resolve("python e react")

    assert (link.kind, link.targets) == ("manual", (0, 1))


def test_lista_vazia_e_requisito_a_mais() -> None:
    link = LinkResolver(JOB_A, {"Docker": []}).resolve("Docker")

    assert (link.kind, link.targets) == ("extra", ())


@pytest.mark.parametrize("links", [{}, {"Docker": None}], ids=["ausente", "null"])
def test_texto_sem_ligacao_fica_pendente(links: dict[str, list[str] | None]) -> None:
    assert LinkResolver(JOB_A, links).resolve("Docker").kind == "pending"


def test_texto_igual_ao_gabarito_vence_a_ligacao_manual() -> None:
    link = LinkResolver(JOB_A, {"Python": ["React"]}).resolve("Python")

    assert (link.kind, link.targets) == ("auto", (0,))


def test_alvo_inexistente_no_gabarito_da_erro() -> None:
    with pytest.raises(EvaluationError, match="'Go' não está no gabarito"):
        LinkResolver(JOB_A, {"Docker": ["Go"]})


def test_make_resolvers_cria_um_por_vaga_com_as_ligacoes_dela() -> None:
    jobs = make_jobs().jobs

    resolvers = make_resolvers(jobs, {"job-a": {"Docker": []}})

    assert set(resolvers) == {"job-a", "job-b", "job-h"}
    assert resolvers["job-a"].resolve("Docker").kind == "extra"
    assert resolvers["job-b"].resolve("Docker").kind == "pending"


def test_make_resolvers_com_vaga_desconhecida_da_erro() -> None:
    with pytest.raises(EvaluationError, match="vaga que não existe: job-x"):
        make_resolvers(make_jobs().jobs, {"job-x": {}})


def test_load_links_sem_arquivo_vale_como_vazio(tmp_path: Path) -> None:
    assert load_links(tmp_path / "links.json") == {}


def test_load_links_com_formato_errado_da_erro(tmp_path: Path) -> None:
    path = tmp_path / "links.json"
    _write(path, {"job-a": {"Docker": "Python"}})

    with pytest.raises(EvaluationError, match="inválido"):
        load_links(path)


def test_add_pending_links_acrescenta_null(tmp_path: Path) -> None:
    path = tmp_path / "links.json"

    added = add_pending_links(path, {"job-a": ["Docker", "Kubernetes"]})

    assert added == 2
    assert json.loads(path.read_text(encoding="utf-8")) == {
        "job-a": {"Docker": None, "Kubernetes": None}
    }


def test_add_pending_links_nao_duplica_por_texto_normalizado(tmp_path: Path) -> None:
    path = tmp_path / "links.json"
    _write(path, {"job-a": {"Docker": []}})

    added = add_pending_links(path, {"job-a": [" docker. ", "Rust", "RUST"]})

    assert added == 1
    assert list(load_links(path)["job-a"]) == ["Docker", "Rust"]


def test_add_pending_links_nunca_apaga_nem_muda_ligacao_existente(tmp_path: Path) -> None:
    path = tmp_path / "links.json"
    existing = {
        "job-a": {"Docker": [], "Python e React": ["Python", "React"]},
        "job-b": {"X": None},
    }
    _write(path, existing)

    add_pending_links(path, {"job-a": ["Docker", "Rust"], "job-h": ["Y"]})

    links = load_links(path)
    assert links["job-a"]["Docker"] == []
    assert links["job-a"]["Python e React"] == ["Python", "React"]
    assert links["job-a"]["Rust"] is None
    assert links["job-b"] == {"X": None}
    assert links["job-h"] == {"Y": None}


def test_add_pending_links_sem_novidade_nao_reescreve_o_arquivo(tmp_path: Path) -> None:
    path = tmp_path / "links.json"

    assert add_pending_links(path, {}) == 0
    assert not path.exists()


def test_add_pending_links_com_arquivo_invalido_nao_sobrescreve(tmp_path: Path) -> None:
    path = tmp_path / "links.json"
    path.write_text("{ isto não é json", encoding="utf-8")

    with pytest.raises(EvaluationError):
        add_pending_links(path, {"job-a": ["Docker"]})

    assert path.read_text(encoding="utf-8") == "{ isto não é json"
