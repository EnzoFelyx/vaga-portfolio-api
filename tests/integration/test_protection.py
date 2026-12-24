"""Proteção contra o uvicorn de verdade: limites de uso, corpo grande e falha da contagem."""

from collections.abc import Iterator
from concurrent.futures import ThreadPoolExecutor

import httpx2

from app.limits import DAILY_LIMIT, MAX_BODY_BYTES, VISITOR_DAILY_LIMIT
from tests.fake_redis import FakeRedis
from tests.integration.conftest import IP_HEADER, REQUEST_TIMEOUT_SECONDS, Service
from tests.integration_app import MODEL_FAILURE_MARKER
from tests.settings import ALLOWED_ORIGIN, FAKE_API_KEY, FAKE_HMAC_SECRET, FAKE_REDIS_TOKEN

VALID_TEXT = "Vaga de teste com Python e FastAPI, para a proteção. MARCADOR-DA-VAGA-77 " * 2
RATE_LIMITED_MESSAGE = "Você chegou ao limite de 10 análises por hoje. Tente de novo amanhã."
DAILY_LIMIT_MESSAGE = "As análises de hoje acabaram. Tente de novo amanhã."
CONCURRENT_REQUESTS = 25
BIG_BODY = b"x" * (MAX_BODY_BYTES + 1)
CHUNK_SIZE = 16 * 1024


def _assert_cors(response: httpx2.Response) -> None:
    assert response.headers["access-control-allow-origin"] == ALLOWED_ORIGIN


def _json_headers(service: Service) -> dict[str, str]:
    return {
        "Content-Type": "application/json",
        "Origin": ALLOWED_ORIGIN,
        IP_HEADER: service.new_ip(),
    }


def _availability(service: Service, ip: str) -> dict[str, object]:
    response = httpx2.get(
        f"{service.base_url}/analyses/availability",
        headers={IP_HEADER: ip},
        timeout=REQUEST_TIMEOUT_SECONDS,
    )
    assert response.headers["cache-control"] == "no-store"
    body: dict[str, object] = response.json()
    return body


def test_a_11a_analise_do_visitante_responde_429(service: Service) -> None:
    ip = service.new_ip()

    statuses = [service.post_analysis(VALID_TEXT, ip=ip).status_code for _ in range(10)]
    eleventh = service.post_analysis(VALID_TEXT, ip=ip)

    assert statuses == [200] * VISITOR_DAILY_LIMIT
    assert eleventh.status_code == 429
    assert eleventh.json() == {"code": "rate_limited", "message": RATE_LIMITED_MESSAGE}
    _assert_cors(eleventh)
    # Outro visitante não é afetado.
    assert service.post_analysis(VALID_TEXT, ip=service.new_ip()).status_code == 200


def test_a_151a_analise_do_dia_responde_503(service: Service) -> None:
    for _ in range(DAILY_LIMIT):
        assert service.post_analysis(VALID_TEXT, ip=service.new_ip()).status_code == 200

    assert _availability(service, service.new_ip()) == {
        "available": False,
        "reason": "daily_limit",
    }
    response = service.post_analysis(VALID_TEXT, ip=service.new_ip())

    assert response.status_code == 503
    assert response.json() == {"code": "daily_limit_reached", "message": DAILY_LIMIT_MESSAGE}
    _assert_cors(response)


def test_disponibilidade_antes_do_teto_nao_incrementa(service: Service) -> None:
    assert _availability(service, service.new_ip()) == {"available": True, "reason": None}
    assert service.redis.increments == 0


def test_pedidos_simultaneos_do_mesmo_visitante_respeitam_o_limite(service: Service) -> None:
    ip = service.new_ip()

    with ThreadPoolExecutor(max_workers=CONCURRENT_REQUESTS) as pool:
        futures = [
            pool.submit(service.post_analysis, VALID_TEXT, ip=ip)
            for _ in range(CONCURRENT_REQUESTS)
        ]
        statuses = sorted(future.result().status_code for future in futures)

    assert statuses.count(200) == VISITOR_DAILY_LIMIT
    assert statuses.count(429) == CONCURRENT_REQUESTS - VISITOR_DAILY_LIMIT


def test_pedido_invalido_nao_conta(service: Service) -> None:
    ip = service.new_ip()

    assert service.post_analysis("curta", ip=ip).status_code == 422
    assert service.post_analysis(VALID_TEXT, ip=ip, language="xx").status_code == 422

    assert service.redis.increments == 0


def test_falha_do_modelo_conta(service: Service) -> None:
    response = service.post_analysis(f"{VALID_TEXT} {MODEL_FAILURE_MARKER}", ip=service.new_ip())

    assert response.status_code == 503
    assert response.json()["code"] == "model_unavailable"
    assert service.redis.increments == 2  # visitante e total


def _chunks(size: int) -> Iterator[bytes]:
    for start in range(0, size, CHUNK_SIZE):
        yield b"x" * min(CHUNK_SIZE, size - start)


def test_corpo_grande_com_content_length_responde_413_sem_contar(service: Service) -> None:
    response = httpx2.post(
        f"{service.base_url}/analyses",
        content=BIG_BODY,
        headers=_json_headers(service),
        timeout=REQUEST_TIMEOUT_SECONDS,
    )

    assert response.status_code == 413
    assert response.json()["code"] == "body_too_large"
    _assert_cors(response)
    assert service.redis.increments == 0


def test_corpo_grande_sem_content_length_responde_413_sem_contar(service: Service) -> None:
    response = httpx2.post(
        f"{service.base_url}/analyses",
        content=_chunks(MAX_BODY_BYTES * 2),  # em pedaços: sem Content-Length
        headers=_json_headers(service),
        timeout=REQUEST_TIMEOUT_SECONDS,
    )

    assert response.status_code == 413
    assert response.json()["code"] == "body_too_large"
    _assert_cors(response)
    assert service.redis.increments == 0


def test_corpo_normal_em_pedacos_passa(service: Service) -> None:
    token = service.new_token().encode()
    body = b'{"text": "' + VALID_TEXT.encode() + b'", "language": "pt", "captcha_token": "' + token
    body += b'"}'

    response = httpx2.post(
        f"{service.base_url}/analyses",
        content=iter([body[:20], body[20:]]),
        headers=_json_headers(service),
        timeout=REQUEST_TIMEOUT_SECONDS,
    )

    assert response.status_code == 200


def _break_redis(redis: FakeRedis, failure: str) -> None:
    redis.failure = failure


def test_falha_da_contagem_nao_derruba_a_analise(service: Service) -> None:
    for failure in ("http", "error200"):
        _break_redis(service.redis, failure)

        response = service.post_analysis(VALID_TEXT, ip=service.new_ip())

        assert response.status_code == 200
        assert _availability(service, service.new_ip()) == {"available": True, "reason": None}

    log = service.log()
    assert "Contagem de uso falhou: UsageStoreError" in log
    assert "Leitura da contagem falhou: UsageStoreError" in log


def test_log_e_chaves_do_redis_sem_ip_segredo_nem_vaga(service: Service) -> None:
    ip = "203.0.113.200"
    service.post_analysis(VALID_TEXT, ip=ip)
    service.post_analysis("curta", ip=ip)
    for _ in range(VISITOR_DAILY_LIMIT):
        service.post_analysis(VALID_TEXT, ip=ip)  # passa do limite: 429 também não pode vazar

    log = service.log()
    for secret in (ip, FAKE_HMAC_SECRET, FAKE_REDIS_TOKEN, FAKE_API_KEY, "MARCADOR-DA-VAGA-77"):
        assert secret not in log
    sent = repr([body for _, _, body in service.redis.requests])
    assert ip not in sent
    assert FAKE_HMAC_SECRET not in sent
    # O token só viaja no cabeçalho de autorização.
    assert all(auth == f"Bearer {FAKE_REDIS_TOKEN}" for _, auth, _ in service.redis.requests)
