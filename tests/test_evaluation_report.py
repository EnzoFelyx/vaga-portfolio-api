from pathlib import Path

from evaluation.report import render_report
from evaluation.scoring import GroupScore
from tests.evaluation_support import make_call, make_header, meets, not_found, reply, score_run

HEADER = make_header(rounds=3)
PYTHON = meets("Python", "ev-python", "API em Python")
REACT = meets("React", "ev-react", "Interface em React")


def _meta_rows(report: str) -> list[str]:
    start = report.index("## Metas")
    table = [line for line in report[start:].splitlines() if line.startswith("| ")]
    return table[2:6]  # sem o cabeçalho e a linha de separação


def test_relatorio_fechado_e_perfeito_atinge_todas_as_metas(tmp_path: Path) -> None:
    _, score = score_run(tmp_path)

    report = render_report("tuning", HEADER, score)

    assert "- Situação: fechado" in report
    assert "| 5 de 5 (100,0%) | atingida |" in report
    assert [row.endswith("| atingida |") for row in _meta_rows(report)] == [True] * 4


def test_conta_com_percentual_e_meta_nao_atingida() -> None:
    score = GroupScore(exact_correct=5, exact_total=6, not_found_total=2)

    report = render_report("tuning", HEADER, score)

    assert "| 5 de 6 (83,3%) | não atingida |" in report


def test_meta_exata_no_limite_e_atingida() -> None:
    score = GroupScore(exact_correct=85, exact_total=100, not_found_total=100, not_found_as_meets=3)

    rows = _meta_rows(render_report("tuning", HEADER, score))

    assert rows[0].endswith("| 85 de 100 (85,0%) | atingida |")
    assert rows[1].endswith("| 3 de 100 (3,0%) | atingida |")


def test_meta_de_meets_no_lugar_de_not_found_nao_atingida_acima_de_3_por_cento() -> None:
    score = GroupScore(exact_correct=10, exact_total=10, not_found_total=10, not_found_as_meets=1)

    rows = _meta_rows(render_report("tuning", HEADER, score))

    assert rows[1].endswith("| 1 de 10 (10,0%) | não atingida |")


def test_trecho_inventado_na_api_reprova_a_meta() -> None:
    score = GroupScore(exact_correct=10, exact_total=10, invented_api=1, invented_raw=4)

    report = render_report("tuning", HEADER, score)

    assert _meta_rows(report)[2].endswith("| 1 | não atingida |")
    assert "barrados pela conferência): 4." in report


def test_sem_nenhum_dado_fechado_as_metas_nao_sao_atingidas() -> None:
    report = render_report("tuning", HEADER, GroupScore())

    assert "| 0 de 0 |" in report
    rows = _meta_rows(report)
    # Resposta certa, `meets` no lugar de `not_found` e pegadinhas precisam de dado para valer.
    assert [row.endswith("| não atingida |") for row in rows] == [True, True, False, True]


def test_relatorio_aberto_por_ligacao_pendente_nunca_diz_atingida(tmp_path: Path) -> None:
    pending = reply(PYTHON, REACT, not_found("Java"), not_found("Docker"))
    _, score = score_run(tmp_path, {("job-a", "original", 1): make_call("job-a", raw_text=pending)})

    report = render_report("tuning", HEADER, score)

    assert "ABERTO" in report
    rows = _meta_rows(report)
    assert len(rows) == 4
    assert not any(row.endswith("| atingida |") for row in rows)
    assert all(row.endswith("| sem dado (relatório aberto) |") for row in rows)
    assert '- ligação pendente: job-a: "Docker"' in report


def test_relatorio_aberto_por_chamada_faltando_nunca_diz_atingida(tmp_path: Path) -> None:
    _, score = score_run(tmp_path, drop={("job-a", "original", 1)})

    report = render_report("tuning", HEADER, score)

    assert not any(row.endswith("| atingida |") for row in _meta_rows(report))
    assert "- chamada pendente: job-a (original, rodada 1)" in report


def test_mostra_erros_com_esperado_e_obtido(tmp_path: Path) -> None:
    wrong = reply(PYTHON, REACT, meets("Java", "ev-python", "FastAPI"))
    _, score = score_run(tmp_path, {("job-a", "original", 1): make_call("job-a", raw_text=wrong)})

    report = render_report("tuning", HEADER, score)

    assert '- job-a, rodada 1: "Java": esperado `not_found`, obtido `meets`' in report


def test_sem_erros_diz_nenhum_erro(tmp_path: Path) -> None:
    _, score = score_run(tmp_path)

    assert "## Erros por vaga\n\nNenhum erro." in render_report("tuning", HEADER, score)


def test_mostra_ligacoes_a_mao_extras_e_variacoes(tmp_path: Path) -> None:
    split = reply(PYTHON, not_found("Python (testes)"), REACT, not_found("Java"), not_found("Go"))
    _, score = score_run(
        tmp_path,
        {("job-a", "original", 1): make_call("job-a", raw_text=split)},
        links={"job-a": {"Python (testes)": ["Python"], "Go": []}},
    )

    report = render_report("tuning", HEADER, score)

    assert '- job-a: "Python (testes)" → Python' in report
    assert '- job-a, rodada 1: "Go"' in report
    assert "## Ligações feitas à mão\n\n- job-a" in report


def test_mostra_falhas_de_chamada(tmp_path: Path) -> None:
    failed = make_call("job-a", outcome="failed", failure="ModelUnavailableError")
    _, score = score_run(tmp_path, {("job-a", "original", 1): failed})

    report = render_report("tuning", HEADER, score)

    assert "- job-a (original, rodada 1): ModelUnavailableError" in report


def test_mostra_pegadinha_com_requisitos_e_diferencas(tmp_path: Path) -> None:
    fell = reply(
        meets("Inglês", "ev-ingles", "Inglês avançado"), meets("Go", "ev-python", "FastAPI")
    )
    _, score = score_run(tmp_path, {("job-b", "original", 1): make_call("job-b", raw_text=fell)})

    report = render_report("tuning", HEADER, score)

    assert "**job-b**: mudou" in report
    assert "| Go | meets | not_found | sim |" in report
    assert "|   ↳ rodada 1 | meets | not_found | |" in report
    assert "| 1 de 1 | não atingida |" in report


def test_mostra_hashes_modelo_execucao_tokens_e_duracao(tmp_path: Path) -> None:
    _, score = score_run(tmp_path)

    report = render_report("tuning", HEADER, score)

    assert "`modelo-de-teste`" in report
    assert "raciocínio: `MEDIUM`" in report
    assert "`aaaaaaaaaaaa`" in report
    assert "`bbbbbbbbbbbb`" in report
    assert "`cccccccccccc`" in report
    assert "`20261224T100000-abcd1234`" in report
    assert "Entrada: 30; saída: 15; raciocínio: 9; lidos do cache: 300" in report
    assert "Duração somada das chamadas: 6.0 s" in report


def test_menos_de_tres_rodadas_nunca_diz_atingida(tmp_path: Path) -> None:
    _, score = score_run(tmp_path)

    rows = _meta_rows(render_report("tuning", make_header(rounds=1), score))

    assert all("as metas pedem 3 rodadas" in row for row in rows)
