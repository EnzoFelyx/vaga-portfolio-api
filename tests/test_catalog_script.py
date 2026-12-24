import json
from pathlib import Path

import pytest

from app.catalog.loader import load_catalog
from scripts.generate_catalog import main
from scripts.sources import SourceError, pdf_text
from tests.pdf_samples import FAKE_RESUME_LINES, make_pdf

TEXT = {"title": "Título", "text": "Texto"}


def _evidence(folder: Path, version: int = 1) -> None:
    data = {
        "version": version,
        "items": [{"id": "a", "path": "/sobre", "pt": TEXT, "en": TEXT}],
    }
    (folder / "evidence.json").write_text(json.dumps(data), encoding="utf-8")


def test_missing_sources_return_1_and_say_fonte_ausente(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    _evidence(tmp_path)
    output = tmp_path / "out.json"

    code = main(["--sources", str(tmp_path), "--output", str(output)])

    assert code == 1
    assert "Fonte ausente" in capsys.readouterr().err
    assert not output.exists()


def test_missing_evidence_returns_1(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    code = main(["--sources", str(tmp_path), "--output", str(tmp_path / "out.json")])

    assert code == 1
    assert "Fonte ausente" in capsys.readouterr().err


def test_evidence_with_version_2_returns_1(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    _evidence(tmp_path, version=2)
    output = tmp_path / "out.json"

    code = main(["--sources", str(tmp_path), "--output", str(output)])

    assert code == 1
    assert "inválido" in capsys.readouterr().err
    assert not output.exists()


def test_evidence_with_broken_json_returns_1(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    (tmp_path / "evidence.json").write_text("{ quebrado", encoding="utf-8")

    code = main(["--sources", str(tmp_path), "--output", str(tmp_path / "out.json")])

    assert code == 1
    assert "Erro:" in capsys.readouterr().err


def test_invalid_pdf_raises_source_error() -> None:
    with pytest.raises(SourceError, match="não é um PDF legível"):
        pdf_text(b"isto nao e um pdf", "curriculo.pdf")


def test_invalid_pdf_in_folder_returns_1(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    _evidence(tmp_path)
    (tmp_path / "curriculo-enzo-felix.pdf").write_bytes(b"lixo")
    (tmp_path / "resume-enzo-felix.pdf").write_bytes(b"lixo")

    code = main(["--sources", str(tmp_path), "--output", str(tmp_path / "out.json")])

    assert code == 1
    assert "PDF" in capsys.readouterr().err


def _fake_sources(folder: Path) -> None:
    """Fontes pequenas e inventadas, com os mesmos nomes de arquivo do site."""
    _evidence(folder)
    (folder / "curriculo-enzo-felix.pdf").write_bytes(make_pdf(FAKE_RESUME_LINES))
    (folder / "resume-enzo-felix.pdf").write_bytes(make_pdf(FAKE_RESUME_LINES))


def test_generation_is_deterministic_and_valid(tmp_path: Path) -> None:
    sources = tmp_path / "sources"
    sources.mkdir()
    _fake_sources(sources)
    first = tmp_path / "first.json"
    second = tmp_path / "second.json"

    assert main(["--sources", str(sources), "--output", str(first)]) == 0
    assert main(["--sources", str(sources), "--output", str(second)]) == 0

    assert first.read_bytes() == second.read_bytes()
    catalog = load_catalog(first)
    ids = {item.id for item in catalog.items}
    assert ids == {"a", "resume.pt.summary.0", "resume.pt.experience.0"} | {
        "resume.en.summary.0",
        "resume.en.experience.0",
    }
    assert "jane" not in first.read_text(encoding="utf-8").lower()
    by_id = {item.id: item for item in catalog.items}
    summary = by_id["resume.en.summary.0"].en
    experience = by_id["resume.en.experience.0"].en
    assert summary is not None
    assert summary.text == "Builds small tools and writes tests."
    assert experience is not None
    assert experience.title == "Experience — Developer, Acme (Jan 2020 - Present)"
