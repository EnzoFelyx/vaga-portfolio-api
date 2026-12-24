# ruff: noqa: RUF001
import pytest

from app.catalog.resume import ResumeProof, split_resume
from tests.resume_samples import FAKE_EMAIL, RESUME_EN, RESUME_PT


def _by_key(text: str) -> dict[str, ResumeProof]:
    return {proof.key: proof for proof in split_resume(text)}


@pytest.mark.parametrize("text", [RESUME_PT, RESUME_EN])
def test_header_does_not_appear_in_any_proof(text: str) -> None:
    for proof in split_resume(text):
        combined = f"{proof.title} {proof.text}"
        assert "FULANA" not in combined
        assert FAKE_EMAIL not in combined
        assert "linkedin" not in combined
        assert "Sao Paulo, Brazil" not in combined
        assert "São Paulo, SP" not in combined


@pytest.mark.parametrize("text", [RESUME_PT, RESUME_EN])
def test_page_footer_is_removed(text: str) -> None:
    for proof in split_resume(text):
        assert "1 / 2" not in proof.text
        assert "2 / 2" not in proof.text


def test_wrapped_lines_are_joined_with_one_space() -> None:
    proofs = _by_key(RESUME_PT)

    assert proofs["resumo-profissional.0"].text == (
        "Desenvolvedora com cinco anos de experiência em aplicativos móveis e APIs."
    )
    assert proofs["experiencia-profissional.0"].text == (
        "Criei o fluxo de login do app com autenticação biométrica."
    )


def test_section_title_is_capitalized() -> None:
    proofs = _by_key(RESUME_PT)

    assert proofs["resumo-profissional.0"].title == "Resumo profissional"
    assert proofs["formacao-academica.0"].title == "Formação acadêmica"


def test_experience_title_has_role_company_period_and_location() -> None:
    proofs = _by_key(RESUME_PT)

    assert proofs["experiencia-profissional.0"].title == (
        "Experiência profissional — Desenvolvedora Mobile, Acme (SaaS) (jun/2026 – Atual, Remoto)"
    )
    assert proofs["experiencia-profissional.2"].title == (
        "Experiência profissional — Estagiária, Beta Ltda (jan/2024 – dez/2025, São Paulo)"
    )
    assert "•" not in proofs["experiencia-profissional.0"].title


def test_experience_title_without_location_has_only_the_period() -> None:
    text = (
        "NOME FICTICIO\nCargo\nCidade\n"
        "EXPERIÊNCIA PROFISSIONAL\nGama | Analista\njan/2020 – dez/2021\nFiz relatórios.\n"
    )
    english = (
        "FICTIONAL NAME\nRole\nCity\n"
        "PROFESSIONAL EXPERIENCE\nGamma | Analyst\nJan 2020 – Dec 2021\nWrote reports.\n"
    )

    assert (
        split_resume(text)[0].title
        == "Experiência profissional — Analista, Gama (jan/2020 – dez/2021)"
    )
    assert split_resume(english)[0].title == (
        "Professional experience — Analyst, Gamma (Jan 2020 – Dec 2021)"
    )


@pytest.mark.parametrize(
    ("period_line", "expected"),
    [
        ("jan/2020 – dez/2021 •", "(jan/2020 – dez/2021)"),
        ("jan/2020 – dez/2021 • Remoto • SP", "(jan/2020 – dez/2021, Remoto • SP)"),
    ],
)
def test_experience_title_with_empty_or_extra_bullet(period_line: str, expected: str) -> None:
    header = "NOME FICTICIO\nCargo\nCidade\nEXPERIÊNCIA PROFISSIONAL\nGama | Analista\n"
    text = f"{header}{period_line}\nFiz relatórios.\n"

    assert split_resume(text)[0].title.endswith(expected)


def test_location_does_not_change_the_sentence_text() -> None:
    for proof in split_resume(RESUME_PT) + split_resume(RESUME_EN):
        assert "Remoto" not in proof.text
        assert "Remote" not in proof.text


def test_experience_items_keep_the_job_title_until_next_job() -> None:
    proofs = _by_key(RESUME_PT)

    assert proofs["experiencia-profissional.1"].title == proofs["experiencia-profissional.0"].title
    assert proofs["experiencia-profissional.1"].text == (
        "Reduzi o tempo de build em 40% com cache de dependências."
    )
    assert proofs["experiencia-profissional.2"].text == "Atuei em testes automatizados."


def test_period_line_is_not_part_of_any_text() -> None:
    for proof in split_resume(RESUME_PT):
        assert "Atual • Remoto" not in proof.text
        assert "Acme (SaaS) | " not in proof.text


def test_keys_restart_at_zero_in_each_section() -> None:
    keys = [proof.key for proof in split_resume(RESUME_PT)]

    assert keys == [
        "resumo-profissional.0",
        "experiencia-profissional.0",
        "experiencia-profissional.1",
        "experiencia-profissional.2",
        "formacao-academica.0",
        "formacao-academica.1",
        "idiomas-certificacoes-cursos.0",
        "idiomas-certificacoes-cursos.1",
        "habilidades-competencias.0",
        "habilidades-competencias.1",
    ]


def test_english_keys_use_english_section_slugs() -> None:
    keys = [proof.key for proof in split_resume(RESUME_EN)]

    assert keys[0] == "professional-summary.0"
    assert "professional-experience.2" in keys
    assert "education.1" in keys
    assert "languages-certifications-courses.1" in keys
    assert "skills-competencies.1" in keys


def test_english_experience_title() -> None:
    proofs = _by_key(RESUME_EN)

    assert proofs["professional-experience.0"].title == (
        "Professional experience — Mobile Developer, Acme (SaaS) (Jun 2026 – Present, Remote)"
    )
    assert proofs["professional-experience.2"].title == (
        "Professional experience — Intern, Beta Ltd (Jan 2024 – Dec 2025, Sao Paulo)"
    )


def test_education_has_one_proof_per_line() -> None:
    proofs = _by_key(RESUME_PT)

    assert proofs["formacao-academica.0"].text == (
        "Tecnólogo em Análise e Desenvolvimento de Sistemas, Faculdade Exemplo (2020–2023)"
    )
    assert (
        proofs["formacao-academica.1"].text == "Técnico em Informática, Escola Exemplo (2017–2019)"
    )


def test_labelled_entry_starts_new_proof() -> None:
    proofs = _by_key(RESUME_PT)

    assert proofs["idiomas-certificacoes-cursos.0"].text == "Inglês: avançado"
    assert proofs["idiomas-certificacoes-cursos.1"].text == "Espanhol: básico."
    assert proofs["habilidades-competencias.0"].text == (
        "Hard Skills: TypeScript, React Native, Python e FastAPI."
    )
    assert proofs["habilidades-competencias.1"].text == (
        "Soft Skills: comunicação, trabalho em equipe."
    )


@pytest.mark.parametrize(
    "text",
    [
        "",
        "   \n\n  ",
        "FULANA DE TAL\nDesenvolvedora\nfulana@exemplo.test\nSão Paulo, SP\n",
        "1 / 2\n",
    ],
)
def test_text_without_sections_gives_no_proofs(text: str) -> None:
    assert split_resume(text) == []


def test_section_without_content_gives_no_proof() -> None:
    text = "FULANA DE TAL\nRESUMO PROFISSIONAL\nEXPERIÊNCIA PROFISSIONAL\nUm texto solto.\n"

    proofs = split_resume(text)

    assert [proof.key for proof in proofs] == ["experiencia-profissional.0"]


def test_last_block_without_final_period_is_kept() -> None:
    text = "FULANA DE TAL\nRESUMO PROFISSIONAL\nTexto sem ponto final\n"

    assert split_resume(text) == [
        ResumeProof("resumo-profissional.0", "Resumo profissional", "Texto sem ponto final")
    ]
