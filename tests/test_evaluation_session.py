import asyncio
import json
from dataclasses import dataclass, replace
from pathlib import Path
from typing import Any

import pytest

from app.analysis.model_client import ModelClient
from evaluation.session import Deps, Options, execute
from tests.evaluation_support import (
    FakeClock,
    GabaritoClient,
    make_jobs,
    meets,
    not_found,
    reply,
    write_catalog,
    write_jobs,
)
from tests.settings import FAKE_API_KEY

TUNING_CALLS = 9  # 3 rodadas: vaga A, vaga B e vaga B sem a pegadinha


@dataclass
class Setup:
    options: Options
    clock: FakeClock
    said: list[str]

    @property
    def results(self) -> Path:
        return self.options.results_dir

    @property
    def report(self) -> Path:
        return self.results / f"report-{self.options.group}.md"

    def files(self) -> list[Path]:
        return sorted(self.results.glob("*.jsonl")) if self.results.exists() else []

    def run(self, client: GabaritoClient | None = None, **changes: Any) -> int:
        chosen = client or GabaritoClient(make_jobs())

        def factory() -> ModelClient:
            return chosen

        options = replace(self.options, **changes)
        return asyncio.run(execute(options, Deps(factory, self.clock.clock(), self.said.append)))


@pytest.fixture
def setup(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Setup:
    monkeypatch.delenv("GEMINI_MODEL", raising=False)
    options = Options(
        wait_seconds=1.0,
        jobs_path=write_jobs(tmp_path),
        catalog_path=write_catalog(tmp_path),
        links_path=tmp_path / "links.json",
        results_dir=tmp_path / "results",
    )
    return Setup(options, FakeClock(), [])


def _no_client() -> ModelClient:
    raise AssertionError("o cliente não deveria ser criado")


def test_roda_tudo_fecha_o_relatorio_e_sai_com_zero(setup: Setup) -> None:
    client = GabaritoClient(make_jobs())

    code = setup.run(client)

    assert code == 0
    assert len(client.requests) == TUNING_CALLS
    assert len(setup.clock.sleeps) == TUNING_CALLS - 1
    report = setup.report.read_text(encoding="utf-8")
    assert "- Situação: fechado" in report
    assert "15 de 15 (100,0%)" in report
    assert len(setup.files()) == 1


def test_rodar_de_novo_nao_chama_o_modelo(setup: Setup) -> None:
    setup.run()
    second = GabaritoClient(make_jobs())

    code = setup.run(second)

    assert code == 0
    assert second.requests == []
    assert any("Nada a chamar" in message for message in setup.said)
    assert len(setup.files()) == 1


def test_interrupcao_pela_cota_do_dia_grava_relatorio_aberto_e_a_retomada_chama_so_o_que_falta(
    setup: Setup,
) -> None:
    interrupted = GabaritoClient(make_jobs(), quota_on_call=3)

    code = setup.run(interrupted)

    assert code == 3
    assert "ABERTO" in setup.report.read_text(encoding="utf-8")
    assert any("cota do dia" in message for message in setup.said)
    resumed = GabaritoClient(make_jobs())
    assert setup.run(resumed) == 0
    assert len(resumed.requests) == TUNING_CALLS - 2
    assert len(setup.files()) == 1
    assert "- Situação: fechado" in setup.report.read_text(encoding="utf-8")


def test_mudar_as_instrucoes_no_meio_cria_arquivo_novo_sem_misturar(
    setup: Setup, monkeypatch: pytest.MonkeyPatch
) -> None:
    setup.run(GabaritoClient(make_jobs(), quota_on_call=4))
    (old,) = setup.files()
    before = old.read_bytes()
    monkeypatch.setattr("evaluation.runs.instructions_hash", lambda: "instrucoes-novas")
    again = GabaritoClient(make_jobs())

    code = setup.run(again)

    assert code == 0
    assert len(again.requests) == TUNING_CALLS
    assert len(setup.files()) == 2
    assert old.read_bytes() == before
    new = next(path for path in setup.files() if path != old)
    assert new.read_text(encoding="utf-8").count('"kind":"call"') == TUNING_CALLS
    assert "instrucoes-novas" in setup.report.read_text(encoding="utf-8")


def test_simular_nao_chama_nem_grava_nada(setup: Setup) -> None:
    code = asyncio.run(
        execute(
            replace(setup.options, dry_run=True),
            Deps(_no_client, setup.clock.clock(), setup.said.append),
        )
    )

    assert code == 0
    assert any("Vou fazer 9 chamada(s)" in message for message in setup.said)
    assert any("Simulação" in message for message in setup.said)
    assert not setup.results.exists()
    assert not setup.options.links_path.exists()
    assert setup.clock.sleeps == []


def test_so_relatorio_funciona_sem_chave(setup: Setup) -> None:
    setup.run()
    setup.report.unlink()

    code = asyncio.run(
        execute(
            replace(setup.options, report_only=True),
            Deps(_no_client, setup.clock.clock(), setup.said.append),
        )
    )

    assert code == 0
    assert setup.report.exists()


def test_so_relatorio_sem_nenhum_resultado_da_erro_claro(setup: Setup) -> None:
    code = setup.run(report_only=True)

    assert code == 1
    assert any("Ainda não há resultado" in message for message in setup.said)


def test_sem_chave_nada_e_gravado(setup: Setup) -> None:
    def no_key() -> ModelClient:
        from evaluation.schemas import EvaluationError

        raise EvaluationError("Falta a variável de ambiente GEMINI_API_KEY.")

    code = asyncio.run(execute(setup.options, Deps(no_key, setup.clock.clock(), setup.said.append)))

    assert code == 1
    assert not setup.results.exists()
    assert any("GEMINI_API_KEY" in message for message in setup.said)


@pytest.mark.parametrize(
    "changes",
    [{}, {"only_job": "job-h"}, {"rounds": 2, "allow_held_out": True}],
    ids=["sem a permissão", "só uma vaga", "rodadas diferentes de 3"],
)
def test_reservadas_recusam_pedido_fora_da_regra_sem_chamar_nem_gravar(
    setup: Setup, changes: dict[str, Any]
) -> None:
    code = asyncio.run(
        execute(
            replace(setup.options, group="held_out", **changes),
            Deps(_no_client, setup.clock.clock(), setup.said.append),
        )
    )

    assert code == 1
    assert not setup.results.exists()
    assert setup.said


def test_reservadas_com_vaga_e_permissao_tambem_sao_recusadas(setup: Setup) -> None:
    code = setup.run(group="held_out", allow_held_out=True, only_job="job-h")

    assert code == 1
    assert not setup.results.exists()


def test_reservadas_rodam_uma_vez_e_a_segunda_e_recusada_sem_mudar_o_resultado(
    setup: Setup,
) -> None:
    first = GabaritoClient(make_jobs())

    assert setup.run(first, group="held_out", allow_held_out=True) == 0
    assert len(first.requests) == 3
    (result,) = setup.files()
    before = result.read_bytes()
    second = GabaritoClient(make_jobs())

    code = setup.run(second, group="held_out", allow_held_out=True)

    assert code == 1
    assert second.requests == []
    assert result.read_bytes() == before
    assert len(setup.files()) == 1
    assert any("uma única vez" in message for message in setup.said)


def test_reservadas_permitem_so_o_relatorio_sem_a_permissao(setup: Setup) -> None:
    setup.run(group="held_out", allow_held_out=True)

    assert setup.run(group="held_out", report_only=True) == 0


def _links(setup: Setup) -> dict[str, dict[str, list[str] | None]]:
    data: dict[str, dict[str, list[str] | None]] = json.loads(
        setup.options.links_path.read_text(encoding="utf-8")
    )
    return data


def test_texto_do_modelo_sem_ligacao_abre_o_relatorio_e_pode_ser_ligado_a_mao(
    setup: Setup,
) -> None:
    other_name = reply(
        meets("Python e FastAPI", "ev-python", "API em Python"),
        meets("React", "ev-react", "Interface em React"),
        not_found("Java"),
    )
    client = GabaritoClient(make_jobs(), overrides={"job-a": other_name})

    code = setup.run(client)

    assert code == 4
    assert "ABERTO" in setup.report.read_text(encoding="utf-8")
    assert _links(setup) == {"job-a": {"Python e FastAPI": None}}
    assert any("acrescentados" in message for message in setup.said)

    setup.options.links_path.write_text(
        json.dumps({"job-a": {"Python e FastAPI": ["Python"]}}), encoding="utf-8"
    )
    assert setup.run(report_only=True) == 0
    report = setup.report.read_text(encoding="utf-8")
    assert "- Situação: fechado" in report
    assert '- job-a: "Python e FastAPI" → Python' in report

    setup.run(report_only=True)
    assert _links(setup) == {"job-a": {"Python e FastAPI": ["Python"]}}


def test_gerar_de_novo_nao_apaga_ligacao_feita(setup: Setup) -> None:
    setup.options.links_path.write_text(
        json.dumps({"job-a": {"Docker": []}, "job-b": {"Ruby": ["Go"]}}), encoding="utf-8"
    )
    extra = reply(
        meets("Python", "ev-python", "API em Python"),
        meets("React", "ev-react", "Interface em React"),
        not_found("Java"),
        not_found("Docker"),
        not_found("Kubernetes"),
    )

    code = setup.run(GabaritoClient(make_jobs(), overrides={"job-a": extra}))

    assert code == 4
    assert _links(setup) == {
        "job-a": {"Docker": [], "Kubernetes": None},
        "job-b": {"Ruby": ["Go"]},
    }


def test_mensagem_de_erro_nunca_inclui_a_chave(
    setup: Setup, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("GEMINI_API_KEY", FAKE_API_KEY)

    setup.run(group="held_out")
    setup.run(report_only=True)

    assert all(FAKE_API_KEY not in message for message in setup.said)


def test_arquivo_de_vagas_invalido_sai_com_erro_e_sem_gravar(setup: Setup) -> None:
    setup.options.jobs_path.write_text("{ nada", encoding="utf-8")

    code = setup.run()

    assert code == 1
    assert not setup.results.exists()


@pytest.mark.parametrize("changed", ["catalog_path", "jobs_path"])
def test_relatorio_recusa_catalogo_ou_gabarito_diferente_do_usado(
    setup: Setup, changed: str
) -> None:
    setup.run()
    before = setup.report.read_bytes()
    path: Path = getattr(setup.options, changed)
    text = path.read_text(encoding="utf-8")
    path.write_text(text.replace("Python", "Pyton"), encoding="utf-8")

    code = setup.run(report_only=True)

    assert code == 1
    assert setup.report.read_bytes() == before
    assert any("mudou depois desta execução" in message for message in setup.said)
