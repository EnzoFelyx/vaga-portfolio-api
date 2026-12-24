import pytest

from app.analysis.model_client import ModelRequirement, ModelResponse
from app.analysis.schemas import RequirementResult
from app.analysis.verify import verify_requirements
from app.catalog.schemas import Catalog, CatalogItem, Language, LocalizedText

URL_A = "https://site.example/projetos/a"
URL_B = "https://site.example/projetos/b"
URL_PT = "https://site.example/curriculo"

_TEXT_A_PT = "Construí uma API em JavaScript.\nTambém usei Java e Python, com Java-based tools."

CATALOG = Catalog(
    version=1,
    items=[
        CatalogItem(
            id="a",
            source="site",
            url=URL_A,
            pt=LocalizedText(title="App de Pagamentos", text=_TEXT_A_PT),
            en=LocalizedText(title="Payments App", text="Built an API in TypeScript   and Go."),
        ),
        CatalogItem(
            id="b",
            source="site",
            url=URL_B,
            pt=LocalizedText(title="Outro Projeto", text="Usei Rust e Kotlin."),
            en=LocalizedText(title="Other Project", text="Used Rust and Kotlin."),
        ),
        CatalogItem(
            id="so-pt",
            source="site",
            url=URL_PT,
            pt=LocalizedText(title="Currículo", text="Experiência com Docker."),
        ),
    ],
)


def _req(
    status: str = "meets",
    evidence_id: str | None = "a",
    excerpt: str | None = "Java e Python",
    requirement: str = "Req",
) -> ModelRequirement:
    return ModelRequirement.model_validate(
        {
            "requirement": requirement,
            "status": status,
            "evidence_id": evidence_id,
            "excerpt": excerpt,
        }
    )


def _verify_one(requirement: ModelRequirement, language: Language = "pt") -> RequirementResult:
    results = verify_requirements(ModelResponse(requirements=[requirement]), CATALOG, language)
    assert len(results) == 1
    return results[0]


def _assert_not_found(result: RequirementResult) -> None:
    assert result.status == "not_found"
    assert result.excerpt is None
    assert result.url is None


def test_trecho_valido_mantem_status_e_usa_url_do_catalogo() -> None:
    result = _verify_one(_req(status="meets"))

    assert result == RequirementResult(
        requirement="Req", status="meets", excerpt="Java e Python", url=URL_A
    )


def test_status_partial_e_mantido() -> None:
    assert _verify_one(_req(status="partial")).status == "partial"


@pytest.mark.parametrize(
    ("excerpt", "expected"),
    [
        ("Java   e \n Python", "Java e Python"),
        ("  Java e Python  ", "Java e Python"),
        ("\tJava e\nPython\n", "Java e Python"),
    ],
)
def test_espacos_e_quebras_sao_normalizados(excerpt: str, expected: str) -> None:
    result = _verify_one(_req(excerpt=excerpt))

    assert result.status == "meets"
    assert result.excerpt == expected


def test_quebra_de_linha_na_prova_equivale_a_espaco() -> None:
    result = _verify_one(_req(excerpt="JavaScript. Também usei"))

    assert result.status == "meets"
    assert result.excerpt == "JavaScript. Também usei"


def test_espacos_multiplos_na_prova_equivalem_a_um() -> None:
    result = _verify_one(_req(excerpt="TypeScript and Go"), language="en")

    assert result.status == "meets"


@pytest.mark.parametrize(
    "excerpt",
    [
        "java e python",  # maiúscula conta
        "JAVA E PYTHON",
        "Construi uma API",  # acento conta
        "Java e Python!",  # pontuação conta: a prova tem vírgula, não exclamação
        "Java, e Python",
    ],
)
def test_diferenca_de_maiuscula_acento_ou_pontuacao_reprova(excerpt: str) -> None:
    _assert_not_found(_verify_one(_req(excerpt=excerpt)))


def test_pontuacao_igual_a_da_prova_e_aprovada() -> None:
    assert _verify_one(_req(excerpt="Java e Python,")).status == "meets"


@pytest.mark.parametrize(
    ("excerpt", "approved"),
    [
        ("Java", True),  # "Java e Python"
        ("Java-based", True),
        ("Java e", True),
        ("ava e Python", False),  # começa no meio de palavra
        ("Java e Pytho", False),  # termina no meio de palavra
        ("Script", False),  # só dentro de JavaScript
        ("Jav", False),
        ("Pytho", False),
    ],
)
def test_limites_de_palavra(excerpt: str, approved: bool) -> None:
    result = _verify_one(_req(excerpt=excerpt))

    assert (result.status == "meets") is approved


def test_java_so_dentro_de_javascript_reprova() -> None:
    catalog = Catalog(
        version=1,
        items=[
            CatalogItem(
                id="js",
                source="site",
                url=URL_A,
                pt=LocalizedText(title="Titulo", text="Só JavaScript aqui."),
            )
        ],
    )
    response = ModelResponse(requirements=[_req(evidence_id="js", excerpt="Java")])

    _assert_not_found(verify_requirements(response, catalog, "pt")[0])


@pytest.mark.parametrize("excerpt", ["", "   ", "\n", "...", "-", "?!", " . "])
def test_trecho_vazio_ou_sem_letra_ou_numero_reprova(excerpt: str) -> None:
    _assert_not_found(_verify_one(_req(excerpt=excerpt)))


def test_trecho_no_titulo_e_aprovado() -> None:
    result = _verify_one(_req(excerpt="App de Pagamentos"))

    assert result.status == "meets"
    assert result.url == URL_A


@pytest.mark.parametrize("excerpt", ["Pagamentos Construí", "App de Pagamentos Construí uma API"])
def test_trecho_atravessando_titulo_e_texto_reprova(excerpt: str) -> None:
    _assert_not_found(_verify_one(_req(excerpt=excerpt)))


def test_trecho_so_no_idioma_pedido() -> None:
    # "Payments App" só existe em inglês.
    assert _verify_one(_req(excerpt="Payments App"), language="en").status == "meets"
    _assert_not_found(_verify_one(_req(excerpt="Payments App"), language="pt"))
    _assert_not_found(_verify_one(_req(excerpt="App de Pagamentos"), language="en"))


def test_prova_sem_o_idioma_pedido_reprova() -> None:
    assert _verify_one(_req(evidence_id="so-pt", excerpt="Docker"), language="pt").status == "meets"
    _assert_not_found(_verify_one(_req(evidence_id="so-pt", excerpt="Docker"), language="en"))


def test_prova_inexistente_reprova() -> None:
    _assert_not_found(_verify_one(_req(evidence_id="nao-existe")))


def test_trecho_de_outra_prova_reprova() -> None:
    # "Rust e Kotlin" está na prova "b", não na "a".
    _assert_not_found(_verify_one(_req(evidence_id="a", excerpt="Rust e Kotlin")))
    assert _verify_one(_req(evidence_id="b", excerpt="Rust e Kotlin")).url == URL_B


@pytest.mark.parametrize("status", ["meets", "partial"])
def test_sem_evidence_id_vira_not_found(status: str) -> None:
    _assert_not_found(_verify_one(_req(status=status, evidence_id=None)))


@pytest.mark.parametrize("status", ["meets", "partial"])
def test_sem_trecho_vira_not_found(status: str) -> None:
    _assert_not_found(_verify_one(_req(status=status, excerpt=None)))


def test_not_found_do_modelo_sai_sem_trecho_e_sem_link() -> None:
    result = _verify_one(_req(status="not_found", evidence_id="a", excerpt="Java e Python"))

    _assert_not_found(result)
    assert result.requirement == "Req"


def test_ordem_e_quantidade_sao_preservadas() -> None:
    response = ModelResponse(
        requirements=[
            _req(requirement="um", excerpt="Rust", evidence_id="b"),
            _req(requirement="dois", excerpt="inventado"),
            _req(requirement="tres", status="not_found", evidence_id=None, excerpt=None),
            _req(requirement="quatro", status="partial", excerpt="Java"),
        ]
    )

    results = verify_requirements(response, CATALOG, "pt")

    assert [r.requirement for r in results] == ["um", "dois", "tres", "quatro"]
    assert [r.status for r in results] == ["meets", "not_found", "not_found", "partial"]


def test_sem_requisitos_devolve_lista_vazia() -> None:
    assert verify_requirements(ModelResponse(requirements=[]), CATALOG, "pt") == []


def test_catalogo_vazio_reprova_tudo() -> None:
    results = verify_requirements(
        ModelResponse(requirements=[_req()]), Catalog(version=1, items=[]), "pt"
    )

    _assert_not_found(results[0])


def _single_item_catalog(item_id: str, text: str) -> Catalog:
    item = CatalogItem(
        id=item_id, source="site", url=URL_A, pt=LocalizedText(title="Título", text=text)
    )
    return Catalog(version=1, items=[item])


def test_acento_decomposto_na_prova_equivale_ao_inteiro() -> None:
    catalog = _single_item_catalog("nfd", "Experiência com Python.")
    response = ModelResponse(requirements=[_req(evidence_id="nfd", excerpt="Experiência com")])

    assert verify_requirements(response, catalog, "pt")[0].status == "meets"


def test_trecho_nao_termina_no_meio_de_palavra_com_acento_decomposto() -> None:
    catalog = _single_item_catalog("nfd", "Café forte.")
    response = ModelResponse(requirements=[_req(evidence_id="nfd", excerpt="Caf")])

    _assert_not_found(verify_requirements(response, catalog, "pt")[0])


def test_sublinhado_faz_parte_da_palavra() -> None:
    catalog = _single_item_catalog("u", "Usei async_io no projeto.")
    response = ModelResponse(requirements=[_req(evidence_id="u", excerpt="async")])

    _assert_not_found(verify_requirements(response, catalog, "pt")[0])
