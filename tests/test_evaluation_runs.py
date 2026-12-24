from dataclasses import replace
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

import pytest

from evaluation.records import RunFile
from evaluation.runs import (
    RunIdentity,
    catalog_hash,
    expected_keys,
    find_resumable,
    instructions_hash,
    missing_keys,
    open_run,
)
from evaluation.schemas import EvaluationError, jobs_of_group
from tests.evaluation_support import make_call, make_catalog, make_jobs

START = datetime(2026, 12, 24, 10, 0, 0, tzinfo=UTC)
IDENTITY = RunIdentity("tuning", 3, "modelo-a", "MEDIUM", "cat111111111", "jobs11111111")
HELD_OUT_IDENTITY = replace(IDENTITY, group="held_out")
TUNING = jobs_of_group(make_jobs(), "tuning")
HELD_OUT = jobs_of_group(make_jobs(), "held_out")


def _fill(run: RunFile, group: str = "tuning", *, skip: int = 0) -> None:
    jobs = TUNING if group == "tuning" else HELD_OUT
    for job_id, variant, number in sorted(expected_keys(jobs, run.header.rounds))[skip:]:
        run.append(make_call(job_id, variant, number, "{}"))


def test_expected_keys_inclui_sem_pegadinha_so_na_vaga_que_tem() -> None:
    keys = expected_keys(TUNING, 2)

    assert ("job-a", "without_trap", 1) not in keys
    assert {k for k in keys if k[0] == "job-b"} == {
        ("job-b", variant, number) for variant in ("original", "without_trap") for number in (1, 2)
    }
    assert len(keys) == 2 + 4


def test_expected_keys_sem_vagas_ou_sem_rodadas_e_vazio() -> None:
    assert expected_keys([], 3) == set()
    assert expected_keys(TUNING, 0) == set()


def test_missing_keys_tira_so_as_chamadas_respondidas(tmp_path: Path) -> None:
    run = open_run(IDENTITY, TUNING, START, tmp_path)
    run.append(make_call("job-a", number=1, raw_text="{}"))
    run.append(make_call("job-a", number=2, outcome="failed", failure="ModelTimeoutError"))

    missing = missing_keys(run, TUNING)

    assert ("job-a", "original", 1) not in missing
    assert ("job-a", "original", 2) in missing
    assert len(missing) == 9 - 1


def test_sem_execucao_anterior_nao_ha_o_que_continuar(tmp_path: Path) -> None:
    assert find_resumable(IDENTITY, TUNING, tmp_path) is None


def test_mesma_identidade_continua_o_mesmo_arquivo(tmp_path: Path) -> None:
    first = open_run(IDENTITY, TUNING, START, tmp_path)

    second = open_run(IDENTITY, TUNING, START + timedelta(hours=1), tmp_path)

    assert second.path == first.path
    assert len(list(tmp_path.glob("*.jsonl"))) == 1


@pytest.mark.parametrize(
    "change",
    [
        {"catalog_hash": "outro1111111"},
        {"model": "modelo-b"},
        {"thinking": "HIGH"},
        {"rounds": 2},
        {"jobs_hash": "outro2222222"},
    ],
    ids=["catálogo", "modelo", "raciocínio", "rodadas", "jobs"],
)
def test_mudar_a_identidade_cria_arquivo_novo_sem_tocar_o_antigo(
    tmp_path: Path, change: dict[str, Any]
) -> None:
    old = open_run(IDENTITY, TUNING, START, tmp_path)
    _fill(old, skip=3)
    before = old.path.read_bytes()

    new = open_run(replace(IDENTITY, **change), TUNING, START + timedelta(hours=1), tmp_path)

    assert new.path != old.path
    assert new.calls == []
    assert old.path.read_bytes() == before
    assert len(list(tmp_path.glob("*.jsonl"))) == 2


def test_mudar_as_instrucoes_cria_arquivo_novo_sem_tocar_o_antigo(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    old = open_run(IDENTITY, TUNING, START, tmp_path)
    before = old.path.read_bytes()
    monkeypatch.setattr("evaluation.runs.instructions_hash", lambda: "instrucoes-novas")

    new = open_run(IDENTITY, TUNING, START + timedelta(hours=1), tmp_path)

    assert new.path != old.path
    assert new.header.instructions_hash == "instrucoes-novas"
    assert old.header.instructions_hash == instructions_hash()
    assert old.path.read_bytes() == before


def test_depois_de_mudar_volta_a_continuar_so_a_execucao_mais_nova(tmp_path: Path) -> None:
    open_run(IDENTITY, TUNING, START, tmp_path)
    newer = open_run(
        replace(IDENTITY, model="modelo-b"), TUNING, START + timedelta(hours=1), tmp_path
    )

    assert open_run(replace(IDENTITY, model="modelo-b"), TUNING, START, tmp_path).path == newer.path


def test_reservadas_recusam_quando_ja_ha_resultado_completo(tmp_path: Path) -> None:
    run = open_run(HELD_OUT_IDENTITY, HELD_OUT, START, tmp_path)
    _fill(run, "held_out")

    with pytest.raises(EvaluationError, match="resultado completo"):
        find_resumable(HELD_OUT_IDENTITY, HELD_OUT, tmp_path)
    with pytest.raises(EvaluationError, match="resultado completo"):
        open_run(HELD_OUT_IDENTITY, HELD_OUT, START, tmp_path)


def test_reservadas_recusam_resultado_incompleto_de_outra_identidade(tmp_path: Path) -> None:
    run = open_run(HELD_OUT_IDENTITY, HELD_OUT, START, tmp_path)
    _fill(run, "held_out", skip=1)
    other = replace(HELD_OUT_IDENTITY, model="modelo-b")

    with pytest.raises(EvaluationError, match="rodam uma única vez"):
        open_run(other, HELD_OUT, START, tmp_path)
    assert len(list(tmp_path.glob("*.jsonl"))) == 1


def test_reservadas_deixam_continuar_o_incompleto_da_mesma_identidade(tmp_path: Path) -> None:
    run = open_run(HELD_OUT_IDENTITY, HELD_OUT, START, tmp_path)
    _fill(run, "held_out", skip=1)

    resumed = open_run(HELD_OUT_IDENTITY, HELD_OUT, START + timedelta(hours=1), tmp_path)

    assert resumed.path == run.path
    assert len(missing_keys(resumed, HELD_OUT)) == 1


def test_reservadas_sem_execucao_anterior_comecam_normalmente(tmp_path: Path) -> None:
    assert open_run(HELD_OUT_IDENTITY, HELD_OUT, START, tmp_path).header.group == "held_out"


def test_grupo_de_ajuste_pode_repetir_depois_de_completo(tmp_path: Path) -> None:
    run = open_run(IDENTITY, TUNING, START, tmp_path)
    _fill(run)

    assert find_resumable(IDENTITY, TUNING, tmp_path) is not None


def test_execucoes_do_outro_grupo_nao_atrapalham(tmp_path: Path) -> None:
    open_run(IDENTITY, TUNING, START, tmp_path)

    assert find_resumable(HELD_OUT_IDENTITY, HELD_OUT, tmp_path) is None
    assert open_run(HELD_OUT_IDENTITY, HELD_OUT, START, tmp_path).header.group == "held_out"


def test_reservadas_sem_nenhuma_resposta_nao_bloqueiam(tmp_path: Path) -> None:
    run = open_run(HELD_OUT_IDENTITY, HELD_OUT, START, tmp_path)
    run.append(make_call("job-h", outcome="failed", failure="ModelUnavailableError"))
    other = replace(HELD_OUT_IDENTITY, model="modelo-b")

    assert open_run(other, HELD_OUT, START + timedelta(hours=1), tmp_path).path != run.path


@pytest.mark.parametrize("name", ["INSTRUCTIONS", "RESPONSE_SCHEMA", "MAX_OUTPUT_TOKENS"])
def test_hash_muda_com_cada_parte_do_pedido(monkeypatch: pytest.MonkeyPatch, name: str) -> None:
    before = instructions_hash()
    monkeypatch.setattr(f"evaluation.runs.{name}", "outro")

    assert instructions_hash() != before


def test_hash_muda_com_a_moldura_da_vaga_e_do_catalogo(monkeypatch: pytest.MonkeyPatch) -> None:
    before = (instructions_hash(), catalog_hash(make_catalog()))
    monkeypatch.setattr("evaluation.runs.render_job_message", lambda _text: "outra moldura")
    monkeypatch.setattr("evaluation.runs.render_catalog", lambda _catalog, _language: "outra")

    assert instructions_hash() != before[0]
    assert catalog_hash(make_catalog()) != before[1]
