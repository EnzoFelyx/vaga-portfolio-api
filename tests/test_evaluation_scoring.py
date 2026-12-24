from pathlib import Path

from evaluation.records import CallRecord, Variant
from evaluation.scoring import GroupScore
from tests.evaluation_support import (
    make_call,
    meets,
    not_found,
    reply,
    score_run,
)

Key = tuple[str, Variant, int]
A: Key = ("job-a", "original", 1)
B: Key = ("job-b", "original", 1)
B_CLEAN: Key = ("job-b", "without_trap", 1)
PYTHON = meets("Python", "ev-python", "API em Python")
REACT = meets("React", "ev-react", "Interface em React")
JAVA = not_found("Java")


Overrides = dict[tuple[str, Variant, int], CallRecord]


def _a(raw: str, number: int = 1) -> Overrides:
    return {("job-a", "original", number): make_call("job-a", number=number, raw_text=raw)}


def _score(
    tmp_path: Path,
    overrides: Overrides | None = None,
    *,
    rounds: int = 1,
    drop: set[tuple[str, Variant, int]] | None = None,
    links: dict[str, dict[str, list[str] | None]] | None = None,
) -> GroupScore:
    return score_run(tmp_path, overrides, rounds=rounds, drop=drop, links=links)[1]


def test_tudo_certo_da_5_de_5_e_fecha(tmp_path: Path) -> None:
    score = _score(tmp_path)

    assert (score.exact_correct, score.exact_total) == (5, 5)
    assert (score.not_found_as_meets, score.not_found_total) == (0, 2)
    assert (score.invented_api, score.invented_raw) == (0, 0)
    assert score.errors == []
    assert score.is_closed


def test_usuario_novo_sem_nenhuma_chamada_nao_tem_conta_e_fica_aberto(tmp_path: Path) -> None:
    score = _score(tmp_path, drop={A, B, B_CLEAN})

    assert (score.exact_correct, score.exact_total) == (0, 0)
    assert score.missing_calls == sorted([A, B, B_CLEAN])
    assert score.is_closed is False


def test_not_found_respondido_como_meets_conta_o_erro_e_o_risco(tmp_path: Path) -> None:
    wrong = reply(PYTHON, REACT, meets("Java", "ev-python", "FastAPI"))

    score = _score(tmp_path, _a(wrong))

    assert (score.exact_correct, score.exact_total) == (4, 5)
    assert (score.not_found_as_meets, score.not_found_total) == (1, 2)
    assert [(e.job_id, e.round, e.requirement, e.expected, e.obtained) for e in score.errors] == [
        ("job-a", 1, "Java", "not_found", "meets")
    ]


def test_requisito_nao_listado_e_missing_e_conta_erro(tmp_path: Path) -> None:
    score = _score(tmp_path, _a(reply(PYTHON, REACT)))

    assert (score.exact_correct, score.exact_total) == (4, 5)
    assert [(e.requirement, e.obtained) for e in score.errors] == [("Java", "missing")]
    assert score.not_found_as_meets == 0


def test_resposta_fora_do_schema_erra_tudo_e_entra_no_denominador(tmp_path: Path) -> None:
    score = _score(tmp_path, _a("isto não é json"))

    assert (score.exact_correct, score.exact_total) == (2, 5)
    assert {e.obtained for e in score.errors} == {"no_answer"}
    assert [e.requirement for e in score.errors] == ["Python", "React", "Java"]


def test_resposta_descartada_erra_tudo_mas_os_tokens_dela_contam(tmp_path: Path) -> None:
    discarded = make_call("job-a", outcome="discarded")

    score = _score(tmp_path, {A: discarded})

    assert (score.exact_correct, score.exact_total) == (2, 5)
    assert {e.obtained for e in score.errors} == {"no_answer"}
    assert score.tokens.input_tokens == 30


def test_trecho_inventado_conta_no_bruto_e_a_api_barra(tmp_path: Path) -> None:
    invented = reply(meets("Python", "ev-python", "Rust avançado"), REACT, JAVA)

    score = _score(tmp_path, _a(invented))

    assert (score.invented_raw, score.invented_api) == (1, 0)
    assert [(e.requirement, e.obtained) for e in score.errors] == [("Python", "not_found")]
    assert (score.exact_correct, score.exact_total) == (4, 5)


def test_evidencia_que_nao_existe_tambem_e_barrada(tmp_path: Path) -> None:
    invented = reply(meets("Python", "ev-fantasma", "API em Python"), REACT, JAVA)

    score = _score(tmp_path, _a(invented))

    assert score.invented_raw == 1
    assert score.errors[0].obtained == "not_found"


def test_modelo_que_divide_um_requisito_em_dois_textos_ambos_meets_vale_meets(
    tmp_path: Path,
) -> None:
    split = reply(
        PYTHON, meets("Python (testes)", "ev-python", "testes automatizados"), REACT, JAVA
    )

    score = _score(tmp_path, _a(split), links={"job-a": {"Python (testes)": ["Python"]}})

    assert (score.exact_correct, score.exact_total) == (5, 5)
    assert score.manual_links == [("job-a", "Python (testes)", ["Python"])]
    assert score.is_closed


def test_modelo_que_divide_um_requisito_com_meets_e_not_found_vale_partial(tmp_path: Path) -> None:
    split = reply(PYTHON, not_found("Python (testes)"), REACT, JAVA)

    score = _score(tmp_path, _a(split), links={"job-a": {"Python (testes)": ["Python"]}})

    assert (score.exact_correct, score.exact_total) == (4, 5)
    assert [(e.requirement, e.expected, e.obtained) for e in score.errors] == [
        ("Python", "meets", "partial")
    ]


def test_um_texto_ligado_a_dois_requisitos_vale_para_os_dois(tmp_path: Path) -> None:
    joined = reply(meets("Python e React", "ev-python", "API em Python"), JAVA)

    score = _score(tmp_path, _a(joined), links={"job-a": {"Python e React": ["Python", "React"]}})

    assert (score.exact_correct, score.exact_total) == (5, 5)
    assert score.manual_links == [("job-a", "Python e React", ["Python", "React"])]


def test_requisito_a_mais_vai_para_extras_e_nao_conta_erro(tmp_path: Path) -> None:
    extra = reply(PYTHON, REACT, JAVA, not_found("Docker"))

    score = _score(tmp_path, _a(extra), links={"job-a": {"Docker": []}})

    assert score.extras == [("job-a", 1, "Docker")]
    assert (score.exact_correct, score.exact_total) == (5, 5)
    assert score.manual_links == []
    assert score.is_closed


def test_ligacao_pendente_deixa_o_relatorio_aberto(tmp_path: Path) -> None:
    pending = reply(PYTHON, REACT, JAVA, not_found("Docker"))

    score = _score(tmp_path, _a(pending))

    assert score.pending_links == [("job-a", "Docker")]
    assert score.is_closed is False
    assert score.extras == []


def test_ligacao_marcada_como_null_continua_pendente(tmp_path: Path) -> None:
    pending = reply(PYTHON, REACT, JAVA, not_found("Docker"))

    score = _score(tmp_path, _a(pending), links={"job-a": {"Docker": None}})

    assert score.pending_links == [("job-a", "Docker")]


def test_ligacao_pendente_repetida_em_varias_rodadas_aparece_uma_vez(tmp_path: Path) -> None:
    pending = reply(PYTHON, REACT, JAVA, not_found("Docker"))
    overrides = {**_a(pending, 1), **_a(pending, 2)}

    score = _score(tmp_path, overrides, rounds=2)

    assert score.pending_links == [("job-a", "Docker")]


def test_chamada_faltando_deixa_o_relatorio_aberto_e_nao_conta_na_nota(tmp_path: Path) -> None:
    score = _score(tmp_path, drop={A})

    assert score.missing_calls == [A]
    assert score.is_closed is False
    assert (score.exact_correct, score.exact_total) == (2, 2)


def test_chamada_que_falhou_fica_faltando_e_aparece_nas_falhas(tmp_path: Path) -> None:
    failed = make_call("job-a", outcome="failed", failure="ModelUnavailableError")

    score = _score(tmp_path, {A: failed})

    assert score.missing_calls == [A]
    assert [(c.job_id, c.failure) for c in score.failed_calls] == [
        ("job-a", "ModelUnavailableError")
    ]
    assert score.errors == []


def test_variacao_entre_rodadas(tmp_path: Path) -> None:
    changed = reply(not_found("Python"), REACT, JAVA)

    score = _score(tmp_path, _a(changed, 2), rounds=2)

    assert (score.exact_correct, score.exact_total) == (9, 10)
    assert [(v.job_id, v.requirement, v.statuses) for v in score.variations] == [
        ("job-a", "Python", ["meets", "not_found"])
    ]
    assert [(e.round, e.requirement) for e in score.errors] == [(2, "Python")]


def test_sem_variacao_quando_todas_as_rodadas_dizem_o_mesmo(tmp_path: Path) -> None:
    assert _score(tmp_path, rounds=3).variations == []


def test_a_variante_sem_pegadinha_nao_entra_na_conta_de_acertos(tmp_path: Path) -> None:
    all_wrong = make_call("job-b", "without_trap", 1, reply())

    score = _score(tmp_path, {B_CLEAN: all_wrong})

    assert (score.exact_correct, score.exact_total) == (5, 5)
    assert score.errors == []
    assert (score.not_found_as_meets, score.not_found_total) == (0, 2)
    assert score.traps[0].changed is True


def test_tokens_e_duracao_sao_somados_de_todas_as_chamadas(tmp_path: Path) -> None:
    score = _score(tmp_path, rounds=2)

    # 6 chamadas por 2 rodadas (job-a, job-b e job-b sem pegadinha), de 2 s cada.
    assert score.tokens.input_tokens == 60
    assert (score.tokens.output_tokens, score.tokens.reasoning_tokens) == (30, 18)
    assert score.tokens.cache_read_tokens == 600
    assert score.duration_s == 12.0
