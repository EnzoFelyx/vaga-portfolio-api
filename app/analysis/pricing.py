"""Custo estimado de uma chamada ao modelo, só para o log. Não é a cobrança.

Preços do `claude-haiku-5-5` em dólares, passados pelo autor no plano da etapa 5 em 2026-12-24
(tabela de preços da Anthropic; não conferidos de novo no código). Valem até 100 mil tokens de
entrada: acima disso a estimativa fica abaixo do real. O pedido da API tem no máximo 10 mil
caracteres de vaga mais o catálogo, bem abaixo dessa faixa.
"""

from app.analysis.model_client import TokenUsage

TOKENS_PER_MILLION = 1_000_000
INPUT_USD_PER_MILLION = 0.10
OUTPUT_USD_PER_MILLION = 0.50
PRICE_TIER_MAX_INPUT_TOKENS = 100_000
# Leitura de cache custa 0,1x o preço da entrada; gravação de 5 minutos, 1,25x.
CACHE_READ_MULTIPLIER = 0.1
CACHE_WRITE_5M_MULTIPLIER = 1.25


def estimate_cost_usd(usage: TokenUsage) -> float:
    """Custo estimado em dólares, a partir dos tokens da chamada."""
    input_cost = INPUT_USD_PER_MILLION * (
        usage.input_tokens
        + usage.cache_read_tokens * CACHE_READ_MULTIPLIER
        + usage.cache_write_tokens * CACHE_WRITE_5M_MULTIPLIER
    )
    output_cost = OUTPUT_USD_PER_MILLION * usage.output_tokens
    return (input_cost + output_cost) / TOKENS_PER_MILLION
