import copy
import json
from pathlib import Path
from typing import Any

import pytest
from pydantic import ValidationError

from evaluation.schemas import (
    DEFAULT_JOBS_PATH,
    EvaluationError,
    JobsFile,
    jobs_of_group,
    load_jobs,
)
from tests.evaluation_support import jobs_data, make_jobs, write_jobs


def _data() -> dict[str, Any]:
    return copy.deepcopy(jobs_data())


def test_arquivo_minimo_e_aceito() -> None:
    jobs = make_jobs()

    assert [job.id for job in jobs.jobs] == ["job-a", "job-b", "job-h"]


def test_recusa_id_de_vaga_repetido() -> None:
    data = _data()
    data["jobs"][1]["id"] = "job-a"

    with pytest.raises(ValidationError, match="id repetido: job-a"):
        JobsFile.model_validate(data)


def test_recusa_requisito_repetido_na_mesma_vaga() -> None:
    data = _data()
    data["jobs"][0]["requirements"].append({"requirement": "Python", "status": "partial"})

    with pytest.raises(ValidationError, match="requisito repetido: Python"):
        JobsFile.model_validate(data)


def test_mesmo_requisito_em_vagas_diferentes_e_aceito() -> None:
    jobs = make_jobs()

    names = [{r.requirement for r in job.requirements} for job in jobs.jobs]
    assert "Python" in names[0]
    assert "Python" in names[2]


def test_recusa_status_invalido() -> None:
    data = _data()
    data["jobs"][0]["requirements"][0]["status"] = "atende"

    with pytest.raises(ValidationError):
        JobsFile.model_validate(data)


def test_recusa_campo_extra_na_vaga_e_no_arquivo() -> None:
    with_job_extra = _data()
    with_job_extra["jobs"][0]["nota"] = "x"
    with_file_extra = _data()
    with_file_extra["nota"] = "x"

    for data in (with_job_extra, with_file_extra):
        with pytest.raises(ValidationError, match="Extra inputs"):
            JobsFile.model_validate(data)


def test_recusa_vaga_sem_requisitos_e_grupo_desconhecido() -> None:
    no_requirements = _data()
    no_requirements["jobs"][0]["requirements"] = []
    wrong_group = _data()
    wrong_group["jobs"][0]["group"] = "outro"

    for data in (no_requirements, wrong_group):
        with pytest.raises(ValidationError):
            JobsFile.model_validate(data)


def test_load_jobs_le_o_arquivo_minimo(tmp_path: Path) -> None:
    assert len(load_jobs(write_jobs(tmp_path)).jobs) == 3


def test_load_jobs_com_arquivo_inexistente_da_erro_de_avaliacao(tmp_path: Path) -> None:
    with pytest.raises(EvaluationError, match="Não consegui ler"):
        load_jobs(tmp_path / "nao-existe.json")


def test_load_jobs_com_json_invalido_da_erro_de_avaliacao(tmp_path: Path) -> None:
    path = tmp_path / "jobs.json"
    path.write_text("{ isto não é json", encoding="utf-8")

    with pytest.raises(EvaluationError, match="inválido"):
        load_jobs(path)


def test_load_jobs_com_campo_extra_nao_mostra_o_conteudo_do_arquivo(tmp_path: Path) -> None:
    data = _data()
    data["jobs"][0]["segredo"] = "VALOR-SECRETO-123"
    path = tmp_path / "jobs.json"
    path.write_text(json.dumps(data), encoding="utf-8")

    with pytest.raises(EvaluationError) as info:
        load_jobs(path)

    assert "VALOR-SECRETO-123" not in str(info.value)


def test_jobs_json_real_tem_12_vagas_8_de_ajuste_4_reservadas_e_72_requisitos() -> None:
    jobs = load_jobs(DEFAULT_JOBS_PATH)

    assert len(jobs.jobs) == 12
    assert len(jobs_of_group(jobs, "tuning")) == 8
    assert len(jobs_of_group(jobs, "held_out")) == 4
    assert sum(len(job.requirements) for job in jobs.jobs) == 72


def test_jobs_of_group_devolve_so_as_vagas_do_grupo() -> None:
    jobs = make_jobs()

    assert [job.id for job in jobs_of_group(jobs, "tuning")] == ["job-a", "job-b"]
    assert [job.id for job in jobs_of_group(jobs, "held_out")] == ["job-h"]


def test_jobs_of_group_com_vaga_pedida_devolve_so_ela() -> None:
    assert [job.id for job in jobs_of_group(make_jobs(), "tuning", "job-b")] == ["job-b"]


def test_jobs_of_group_com_vaga_inexistente_da_erro() -> None:
    with pytest.raises(EvaluationError, match="'nao-existe' não existe no grupo tuning"):
        jobs_of_group(make_jobs(), "tuning", "nao-existe")


def test_jobs_of_group_com_vaga_de_outro_grupo_da_erro() -> None:
    with pytest.raises(EvaluationError, match="não existe no grupo tuning"):
        jobs_of_group(make_jobs(), "tuning", "job-h")
