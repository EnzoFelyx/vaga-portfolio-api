from dataclasses import replace
from pathlib import Path

import pytest

from evaluation.session import Options
from scripts import evaluate
from tests.evaluation_support import write_catalog, write_jobs
from tests.settings import FAKE_API_KEY


@pytest.fixture(autouse=True)
def _isolated_paths(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """Aponta jobs, catálogo, ligações e resultados para a pasta do teste, nunca para os reais."""
    results = tmp_path / "results"
    original_parse = evaluate._parse

    def parse(argv: list[str] | None) -> Options:
        return replace(
            original_parse(argv),
            jobs_path=write_jobs(tmp_path),
            catalog_path=write_catalog(tmp_path),
            links_path=tmp_path / "links.json",
            results_dir=results,
        )

    monkeypatch.setattr(evaluate, "_parse", parse)
    monkeypatch.delenv("GEMINI_MODEL", raising=False)
    return results


def test_reservadas_sem_permissao_devolve_1_sem_rede(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str], _isolated_paths: Path
) -> None:
    monkeypatch.setenv("GEMINI_API_KEY", FAKE_API_KEY)

    code = evaluate.main(["--grupo", "held_out"])

    out = capsys.readouterr().out
    assert code == 1
    assert "--rodar-reservadas" in out
    assert FAKE_API_KEY not in out
    assert not _isolated_paths.exists()


def test_simular_nao_precisa_de_chave_e_nao_grava(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str], _isolated_paths: Path
) -> None:
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)

    code = evaluate.main(["--simular"])

    out = capsys.readouterr().out
    assert code == 0
    assert "Vou fazer 9 chamada(s)" in out
    assert "Simulação" in out
    assert not _isolated_paths.exists()


def test_sem_chave_e_sem_simular_devolve_1_citando_a_variavel(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str], _isolated_paths: Path
) -> None:
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)

    code = evaluate.main([])

    out = capsys.readouterr().out
    assert code == 1
    assert "GEMINI_API_KEY" in out
    assert not _isolated_paths.exists()


def test_chave_so_com_espacos_vale_como_ausente(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str], _isolated_paths: Path
) -> None:
    monkeypatch.setenv("GEMINI_API_KEY", "   ")

    code = evaluate.main([])

    assert code == 1
    assert "GEMINI_API_KEY" in capsys.readouterr().out
    assert not _isolated_paths.exists()


def test_so_relatorio_sem_resultado_devolve_1_sem_pedir_chave(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)

    code = evaluate.main(["--so-relatorio"])

    assert code == 1
    assert "Ainda não há resultado" in capsys.readouterr().out
