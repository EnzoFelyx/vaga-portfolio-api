from fastapi.testclient import TestClient

from app.config import Settings
from app.main import create_app

ALLOWED_ORIGIN = "https://site.example"
OTHER_ORIGIN = "https://outro.example"


def _client() -> TestClient:
    return TestClient(create_app(Settings(allowed_origin=ALLOWED_ORIGIN)))


def _preflight(client: TestClient, origin: str) -> tuple[int, str | None]:
    response = client.options(
        "/health",
        headers={"Origin": origin, "Access-Control-Request-Method": "GET"},
    )
    return response.status_code, response.headers.get("access-control-allow-origin")


def test_pre_voo_com_origem_permitida_devolve_200_e_a_origem() -> None:
    status, allow_origin = _preflight(_client(), ALLOWED_ORIGIN)

    assert status == 200
    assert allow_origin == ALLOWED_ORIGIN


def test_pre_voo_com_outra_origem_devolve_400_sem_cabecalho_cors() -> None:
    status, allow_origin = _preflight(_client(), OTHER_ORIGIN)

    assert status == 400
    assert allow_origin is None


def test_get_com_origem_permitida_devolve_o_cabecalho_cors() -> None:
    response = _client().get("/health", headers={"Origin": ALLOWED_ORIGIN})

    assert response.status_code == 200
    assert response.headers["access-control-allow-origin"] == ALLOWED_ORIGIN


def test_erro_500_com_origem_permitida_devolve_o_cabecalho_cors() -> None:
    app = create_app(Settings(allowed_origin=ALLOWED_ORIGIN))

    @app.get("/test/boom")
    async def boom() -> None:
        raise RuntimeError("falha")

    client = TestClient(app, raise_server_exceptions=False)

    allowed = client.get("/test/boom", headers={"Origin": ALLOWED_ORIGIN})
    other = client.get("/test/boom", headers={"Origin": OTHER_ORIGIN})

    assert allowed.status_code == other.status_code == 500
    assert allowed.headers["access-control-allow-origin"] == ALLOWED_ORIGIN
    assert "Origin" in allowed.headers["vary"]
    assert "access-control-allow-origin" not in other.headers
    assert "Origin" in other.headers["vary"]


def test_get_com_outra_origem_nao_devolve_o_cabecalho_cors() -> None:
    response = _client().get("/health", headers={"Origin": OTHER_ORIGIN})

    assert "access-control-allow-origin" not in response.headers
