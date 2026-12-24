from datetime import UTC, datetime

import pytest

from app.usage.day import usage_day
from app.usage.visitor import UNKNOWN_VISITOR, total_key, visitor_id, visitor_key

DAY = usage_day(datetime(2026, 12, 24, 12, tzinfo=UTC))
OTHER_DAY = usage_day(datetime(2026, 12, 25, 12, tzinfo=UTC))
SECRET = "segredo-de-mentira"  # noqa: S105
IP = "203.0.113.7"


def test_ipv4_do_cabecalho_da_vercel_e_usado_como_esta() -> None:
    assert visitor_id({"x-vercel-forwarded-for": IP}) == IP


def test_x_real_ip_e_usado_quando_nao_ha_cabecalho_da_vercel() -> None:
    assert visitor_id({"x-real-ip": IP}) == IP


def test_cabecalho_da_vercel_tem_prioridade_sobre_x_real_ip() -> None:
    headers = {"x-vercel-forwarded-for": IP, "x-real-ip": "198.51.100.1"}

    assert visitor_id(headers) == IP


def test_cabecalho_invalido_cai_para_o_segundo() -> None:
    headers = {"x-vercel-forwarded-for": "nao-e-ip", "x-real-ip": IP}

    assert visitor_id(headers) == IP


def test_lista_separada_por_virgula_usa_o_primeiro() -> None:
    assert visitor_id({"x-vercel-forwarded-for": f"{IP}, 198.51.100.1"}) == IP


def test_ipv6_do_mesmo_64_da_o_mesmo_id() -> None:
    a = visitor_id({"x-vercel-forwarded-for": "2001:db8:1:2:aaaa::1"})
    b = visitor_id({"x-vercel-forwarded-for": "2001:db8:1:2:bbbb:cccc:dddd:eeee"})

    assert a == b


def test_ipv6_de_64_diferentes_da_ids_diferentes() -> None:
    a = visitor_id({"x-vercel-forwarded-for": "2001:db8:1:2::1"})
    b = visitor_id({"x-vercel-forwarded-for": "2001:db8:1:3::1"})

    assert a != b


def test_ipv4_mapeado_em_ipv6_vira_o_ipv4() -> None:
    assert visitor_id({"x-vercel-forwarded-for": "::ffff:1.2.3.4"}) == "1.2.3.4"


@pytest.mark.parametrize("value", ["", "   ", "lixo", "999.1.1.1", "1.2.3", ",", "<script>"])
def test_cabecalho_sem_ip_valido_cai_no_visitante_desconhecido(value: str) -> None:
    assert visitor_id({"x-vercel-forwarded-for": value, "x-real-ip": value}) == UNKNOWN_VISITOR


def test_sem_cabecalhos_o_visitante_e_desconhecido() -> None:
    assert visitor_id({}) == UNKNOWN_VISITOR


def test_chave_do_visitante_e_hmac_hexadecimal_com_prefixo() -> None:
    key = visitor_key(SECRET, DAY, IP)

    prefix, _, digest = key.rpartition(":")
    assert prefix == "usage:visitor"
    assert len(digest) == 64
    assert int(digest, 16) >= 0


def test_chave_do_visitante_e_estavel_para_os_mesmos_dados() -> None:
    assert visitor_key(SECRET, DAY, IP) == visitor_key(SECRET, DAY, IP)


def test_chave_do_visitante_muda_com_segredo_dia_e_visitante() -> None:
    base = visitor_key(SECRET, DAY, IP)

    assert visitor_key("outro-segredo", DAY, IP) != base
    assert visitor_key(SECRET, OTHER_DAY, IP) != base
    assert visitor_key(SECRET, DAY, "198.51.100.1") != base


def test_chave_do_visitante_nao_contem_o_ip_nem_o_segredo() -> None:
    key = visitor_key(SECRET, DAY, IP)

    assert IP not in key
    assert SECRET not in key


def test_chave_do_total_tem_o_dia_e_nenhum_dado_de_visitante() -> None:
    assert total_key(DAY) == "usage:total:2026-12-24"
    assert total_key(OTHER_DAY) != total_key(DAY)


def test_ipv6_com_escopo_conta_como_o_endereco_sem_escopo() -> None:
    scoped = visitor_id({"x-vercel-forwarded-for": "2001:db8::1%eth0"})

    assert scoped == visitor_id({"x-vercel-forwarded-for": "2001:db8::1"})
    assert scoped != UNKNOWN_VISITOR
