"""Divide o texto extraído de um currículo em provas (função pura, sem ler PDF nem rede)."""

import re
import unicodedata
from dataclasses import dataclass

# Rodapé de página ("1 / 2").
_PAGE_FOOTER = re.compile(r"^\d+ / \d+$")
# Separa empresa e cargo ("Vendd (SaaS) | Desenvolvedor Mobile").
_JOB_SEPARATOR = " | "
# Linha de período do cargo: ano, travessão (ou hífen) e a data final.
# Exemplo: "jun/2026 [travessão] Atual • Remoto".
_PERIOD_LINE = re.compile(r"^\S.*\d{4}\s*[-\N{EN DASH}\N{EM DASH}]\s*\S")
# Início de uma entrada rotulada ("Hard Skills: ...", "Languages: ...").
_LABEL = re.compile(r"^[^\W\d_][^:|.]{0,30}:\s")
_LOCATION_SEPARATOR = "•"
# Cabeçalho de seção: só letras maiúsculas ("HABILIDADES & COMPETÊNCIAS"), com letras o bastante
# para não confundir com uma sigla solta ("CI") no fim de uma linha quebrada.
_MIN_HEADING_LETTERS = 4


@dataclass(frozen=True)
class ResumeProof:
    """Uma prova tirada do currículo."""

    key: str  # `<seção>.<n>`, estável enquanto a ordem das provas não mudar
    title: str
    text: str


def _is_heading(line: str) -> bool:
    letters = [char for char in line if char.isalpha()]
    return len(letters) >= _MIN_HEADING_LETTERS and all(char.isupper() for char in letters)


def _slugify(value: str) -> str:
    ascii_text = unicodedata.normalize("NFKD", value).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z0-9]+", "-", ascii_text.lower()).strip("-")


def _closes_block(line: str, following: str | None) -> bool:
    """Uma entrada termina em ponto final, ou em ")" quando a próxima linha começa em maiúscula."""
    if line.endswith("."):
        return True
    return line.endswith(")") and (following is None or following[:1].isupper())


def _job_title(section_title: str, header: str, period_line: str) -> str:
    company, _, role = header.rpartition(_JOB_SEPARATOR)
    period, _, location = (part.strip() for part in period_line.partition(_LOCATION_SEPARATOR))
    when = f"{period}, {location}" if location else period
    return f"{section_title} — {role}, {company} ({when})"


def split_resume(text: str) -> list[ResumeProof]:
    """Divide o texto do currículo em provas.

    - Tudo antes da primeira seção (nome na primeira linha, cidade, contatos) fica de fora.
    - Linhas quebradas pela largura da página são juntas numa só entrada.
    - O título é a seção; na experiência, a seção, o cargo, a empresa, o período e o local
      (o que vem depois do "•" na linha de período, se houver). O texto das frases não muda.
    """
    lines = [line.strip() for line in text.splitlines()]
    lines = [line for line in lines if line and not _PAGE_FOOTER.match(line)]

    proofs: list[ResumeProof] = []
    section_slug = ""
    section_title: str | None = None
    title = ""
    count = 0
    buffer: list[str] = []

    def flush() -> None:
        nonlocal count
        if buffer:
            proofs.append(ResumeProof(f"{section_slug}.{count}", title, " ".join(buffer)))
            count += 1
            buffer.clear()

    index = 0
    while index < len(lines):
        line = lines[index]
        following = lines[index + 1] if index + 1 < len(lines) else None
        is_first_line = index == 0
        index += 1
        # A primeira linha é o nome (também em maiúsculas), não uma seção.
        if _is_heading(line) and not is_first_line:
            flush()
            section_slug, section_title, count = _slugify(line), line.capitalize(), 0
            title = section_title
            continue
        if section_title is None:
            continue
        if _JOB_SEPARATOR in line and following is not None and _PERIOD_LINE.match(following):
            flush()
            title = _job_title(section_title, line, following)
            index += 1
            continue
        if buffer and _LABEL.match(line):
            flush()
        buffer.append(line)
        if _closes_block(line, following):
            flush()
    flush()
    return proofs
