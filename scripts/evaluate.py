"""Roda a avaliação da análise (vagas de teste contra o gabarito) e gera o relatório.

Uso (da raiz do projeto):
    uv run python -m scripts.evaluate --simular           # mostra quantas chamadas faria
    uv run python -m scripts.evaluate                      # grupo de ajuste (tuning), 3 rodadas
    uv run python -m scripts.evaluate --so-relatorio       # só relatório, sem chamar o modelo
    uv run python -m scripts.evaluate --grupo held_out --rodar-reservadas

A chave vem da variável de ambiente `GEMINI_API_KEY`: com ela no `.env`, use
`uv run --env-file .env python -m scripts.evaluate`. Códigos de saída:
0 pronto; 1 erro; 3 cota do dia esgotada; 4 relatório aberto (pendência); 5 falhas seguidas.
"""

import argparse
import asyncio
import os
import sys
import time
from datetime import UTC, datetime

from app.analysis.gemini_client import GeminiModelClient
from app.analysis.model_client import ModelClient
from app.config import DEFAULT_MODEL
from evaluation.runner import DEFAULT_WAIT_SECONDS, Clock
from evaluation.schemas import EvaluationError
from evaluation.session import DEFAULT_ROUNDS, EXIT_ERROR, Deps, Options, execute


def _real_client() -> ModelClient:
    key = os.environ.get("GEMINI_API_KEY", "").strip()
    if not key:
        raise EvaluationError("Falta a variável de ambiente GEMINI_API_KEY.")
    model = os.environ.get("GEMINI_MODEL", "").strip() or DEFAULT_MODEL
    return GeminiModelClient(api_key=key, model=model)


def _say(message: str) -> None:
    sys.stdout.write(message + "\n")


def _parse(argv: list[str] | None) -> Options:
    parser = argparse.ArgumentParser(description="Avalia a análise com as vagas de teste.")
    parser.add_argument("--grupo", choices=["tuning", "held_out"], default="tuning")
    parser.add_argument("--rodadas", type=int, default=DEFAULT_ROUNDS)
    parser.add_argument("--vaga", help="roda só esta vaga (id do jobs.json)")
    parser.add_argument("--espera", type=float, default=DEFAULT_WAIT_SECONDS, help="segundos")
    parser.add_argument("--so-relatorio", action="store_true", help="não chama o modelo")
    parser.add_argument("--simular", action="store_true", help="mostra o plano e sai")
    parser.add_argument("--rodar-reservadas", action="store_true", help="exigido com held_out")
    args = parser.parse_args(argv)
    return Options(
        group=args.grupo,
        rounds=args.rodadas,
        only_job=args.vaga,
        wait_seconds=args.espera,
        report_only=args.so_relatorio,
        dry_run=args.simular,
        allow_held_out=args.rodar_reservadas,
    )


def main(argv: list[str] | None = None) -> int:
    options = _parse(argv)
    clock = Clock(now=lambda: datetime.now(UTC), monotonic=time.monotonic, sleep=asyncio.sleep)
    try:
        return asyncio.run(execute(options, Deps(_real_client, clock, _say)))
    except EvaluationError as error:  # chave ausente, antes de qualquer chamada
        _say(f"Erro: {error}")
        return EXIT_ERROR


if __name__ == "__main__":
    sys.exit(main())
