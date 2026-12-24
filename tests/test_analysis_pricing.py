import pytest

from app.analysis.model_client import TokenUsage
from app.analysis.pricing import estimate_cost_usd


def test_um_milhao_de_tokens_de_entrada_custa_dez_centavos() -> None:
    usage = TokenUsage(input_tokens=1_000_000, output_tokens=0)

    assert estimate_cost_usd(usage) == pytest.approx(0.10)


def test_um_milhao_de_tokens_de_saida_custa_cinquenta_centavos() -> None:
    usage = TokenUsage(input_tokens=0, output_tokens=1_000_000)

    assert estimate_cost_usd(usage) == pytest.approx(0.50)


def test_leitura_de_cache_custa_um_decimo_da_entrada() -> None:
    usage = TokenUsage(input_tokens=0, output_tokens=0, cache_read_tokens=1_000_000)

    assert estimate_cost_usd(usage) == pytest.approx(0.01)


def test_gravacao_de_cache_custa_uma_vez_e_um_quarto_da_entrada() -> None:
    usage = TokenUsage(input_tokens=0, output_tokens=0, cache_write_tokens=1_000_000)

    assert estimate_cost_usd(usage) == pytest.approx(0.125)


def test_custo_soma_todas_as_partes() -> None:
    usage = TokenUsage(
        input_tokens=1_000_000,
        output_tokens=1_000_000,
        cache_read_tokens=1_000_000,
        cache_write_tokens=1_000_000,
    )

    assert estimate_cost_usd(usage) == pytest.approx(0.10 + 0.50 + 0.01 + 0.125)


def test_uso_zerado_custa_zero() -> None:
    assert estimate_cost_usd(TokenUsage(input_tokens=0, output_tokens=0)) == 0


def test_chamada_pequena_com_valores_calculados_a_mao() -> None:
    usage = TokenUsage(
        input_tokens=100, output_tokens=50, cache_read_tokens=2000, cache_write_tokens=400
    )

    # (100 + 200 + 500) * 0,10 / 1e6 + 50 * 0,50 / 1e6 = 0,00008 + 0,000025
    assert estimate_cost_usd(usage) == pytest.approx(0.000105)
