from pathlib import Path

import pytest

from evaluation.records import RunFile, list_runs
from evaluation.schemas import EvaluationError
from tests.evaluation_support import make_call, make_header


def _create(tmp_path: Path) -> RunFile:
    return RunFile.create(tmp_path / "tuning-x.jsonl", make_header())


def test_grava_cabecalho_e_uma_linha_por_chamada(tmp_path: Path) -> None:
    run = _create(tmp_path)
    run.append(make_call("job-a", number=1, raw_text="{}"))
    run.append(make_call("job-a", number=2, raw_text="{}"))

    lines = run.path.read_text(encoding="utf-8").splitlines()

    assert len(lines) == 3
    assert '"kind":"run"' in lines[0]
    assert all('"kind":"call"' in line for line in lines[1:])


def test_le_de_volta_o_que_gravou(tmp_path: Path) -> None:
    run = _create(tmp_path)
    run.append(make_call("job-a", raw_text="{}"))

    read = RunFile.read(run.path)

    assert read.header == make_header()
    assert [call.key() for call in read.calls] == [("job-a", "original", 1)]
    assert read.skipped_lines == 0


def test_cria_a_pasta_de_resultados_se_nao_existir(tmp_path: Path) -> None:
    run = RunFile.create(tmp_path / "a" / "b" / "tuning-x.jsonl", make_header())

    assert run.path.exists()


def test_leitura_ignora_linha_cortada_no_meio(tmp_path: Path) -> None:
    run = _create(tmp_path)
    run.append(make_call("job-a", raw_text="{}"))
    with run.path.open("a", encoding="utf-8") as handle:
        handle.write('{"kind":"call","job_id":"job-b","variant":"orig')

    read = RunFile.read(run.path)

    assert [call.job_id for call in read.calls] == ["job-a"]
    assert read.skipped_lines == 1


def test_append_depois_de_linha_cortada_comeca_em_linha_propria(tmp_path: Path) -> None:
    run = _create(tmp_path)
    with run.path.open("a", encoding="utf-8") as handle:
        handle.write('{"kind":"call","job_id":"job-b","vari')
    resumed = RunFile.read(run.path)

    resumed.append(make_call("job-a", raw_text="{}"))

    again = RunFile.read(run.path)
    assert [call.job_id for call in again.calls] == ["job-a"]
    assert again.skipped_lines == 1
    assert len(run.path.read_text(encoding="utf-8").splitlines()) == 3


def test_linhas_em_branco_nao_contam_como_cortadas(tmp_path: Path) -> None:
    run = _create(tmp_path)
    with run.path.open("a", encoding="utf-8") as handle:
        handle.write("\n\n")

    assert RunFile.read(run.path).skipped_lines == 0


def test_arquivo_sem_cabecalho_legivel_da_erro(tmp_path: Path) -> None:
    path = tmp_path / "tuning-x.jsonl"
    path.write_text('{"kind":"run","run_id":"corta', encoding="utf-8")

    with pytest.raises(EvaluationError, match="não tem cabeçalho legível"):
        RunFile.read(path)


def test_arquivo_vazio_da_erro(tmp_path: Path) -> None:
    path = tmp_path / "tuning-x.jsonl"
    path.write_text("", encoding="utf-8")

    with pytest.raises(EvaluationError, match="não tem cabeçalho legível"):
        RunFile.read(path)


def test_arquivo_inexistente_da_erro_de_avaliacao(tmp_path: Path) -> None:
    with pytest.raises(EvaluationError, match="Não consegui ler"):
        RunFile.read(tmp_path / "nao-existe.jsonl")


def test_chamada_falha_nao_entra_em_done_keys_e_a_respondida_entra(tmp_path: Path) -> None:
    run = _create(tmp_path)
    run.append(make_call("job-a", number=1, outcome="failed", failure="ModelUnavailableError"))
    run.append(make_call("job-a", number=2, raw_text="{}"))
    run.append(make_call("job-a", number=3, outcome="discarded"))
    run.append(make_call("job-b", number=1, outcome="discarded"))

    assert run.done_keys() == {
        ("job-a", "original", 2),
        ("job-a", "original", 3),
        ("job-b", "original", 1),
    }


def test_falha_seguida_de_sucesso_na_mesma_chamada_conta_como_feita(tmp_path: Path) -> None:
    run = _create(tmp_path)
    run.append(make_call("job-a", outcome="failed", failure="ModelTimeoutError"))
    run.append(make_call("job-a", raw_text="{}"))

    assert run.done_keys() == {("job-a", "original", 1)}


def test_list_runs_sem_pasta_devolve_lista_vazia(tmp_path: Path) -> None:
    assert list_runs("tuning", tmp_path / "nao-existe") == []


def test_list_runs_separa_por_grupo_e_ordena_pela_data(tmp_path: Path) -> None:
    older = make_header().model_copy(update={"run_id": "a", "started_at": "2026-12-23T10:00:00"})
    newer = make_header().model_copy(update={"run_id": "b", "started_at": "2026-12-24T10:00:00"})
    RunFile.create(tmp_path / "tuning-b.jsonl", newer)
    RunFile.create(tmp_path / "tuning-a.jsonl", older)
    RunFile.create(tmp_path / "held_out-c.jsonl", make_header(group="held_out"))

    runs = list_runs("tuning", tmp_path)

    assert [run.header.run_id for run in runs] == ["a", "b"]


@pytest.mark.parametrize("separator", ["\u2028", "\u2029", "\x85"])
def test_separador_unicode_no_texto_do_modelo_nao_perde_a_chamada(
    tmp_path: Path, separator: str
) -> None:
    run = _create(tmp_path)
    run.append(make_call("job-a", raw_text=f"antes{separator}depois"))

    again = RunFile.read(run.path)

    assert again.skipped_lines == 0
    assert again.calls[0].raw_text == f"antes{separator}depois"
