"""Apoio dos testes de `POST /analyses`: app com catálogo de teste e modelo falso."""

import json
from pathlib import Path

from fastapi.testclient import TestClient
from httpx2 import Response

from app.analysis.model_client import ModelClient, get_model_client
from app.catalog.schemas import Catalog, CatalogItem, LocalizedText
from app.config import Settings
from app.main import create_app
from tests.fake_model import FakeModelClient
from tests.settings import fake_settings

URL_A = "https://x.example/projeto-a"
URL_B = "https://x.example/projeto-b"
JOB_MARKER = "MARCADOR-DA-VAGA-9"
JOB_TEXT = f"Procuramos pessoa desenvolvedora com Python e FastAPI. {JOB_MARKER}"
EXCERPT_A = "API em Python com FastAPI"
EXCERPT_B = "Aplicativo em React Native"

CATALOG = Catalog(
    version=1,
    items=[
        CatalogItem(
            id="projeto-a",
            source="site",
            url=URL_A,
            pt=LocalizedText(
                title="API de vagas", text=f"Construí uma {EXCERPT_A} e testes automatizados."
            ),
            en=LocalizedText(title="Jobs API", text="I built an API in Python with FastAPI."),
        ),
        CatalogItem(
            id="projeto-b",
            source="site",
            url=URL_B,
            pt=LocalizedText(title="App mobile", text=f"{EXCERPT_B} com TypeScript."),
            en=LocalizedText(title="Mobile app", text="React Native app with TypeScript."),
        ),
    ],
)


def requirement(
    name: str,
    status: str,
    evidence_id: str | None = None,
    excerpt: str | None = None,
) -> dict[str, object]:
    return {"requirement": name, "status": status, "evidence_id": evidence_id, "excerpt": excerpt}


def raw_response(*requirements: dict[str, object]) -> str:
    return json.dumps({"requirements": list(requirements)})


def make_client(
    tmp_path: Path, fake: FakeModelClient, *, settings: Settings | None = None
) -> TestClient:
    """Sobe a API com o catálogo de teste e o modelo falso."""
    catalog_path = tmp_path / "catalog.json"
    catalog_path.write_text(CATALOG.model_dump_json(), encoding="utf-8")
    app = create_app(
        settings if settings is not None else fake_settings(), catalog_path=catalog_path
    )
    as_client: ModelClient = fake
    app.dependency_overrides[get_model_client] = lambda: as_client
    # Estes testes não são do captcha: sem verificador, mesmo com `production` e a chave de
    # mentira. Os testes do captcha põem o verificador falso depois.
    app.state.captcha_verifier = None
    return TestClient(app, raise_server_exceptions=False)


def post_analysis(
    tmp_path: Path,
    fake: FakeModelClient,
    *,
    text: str = JOB_TEXT,
    language: str = "pt",
    headers: dict[str, str] | None = None,
    settings: Settings | None = None,
) -> Response:
    """Sobe a API com o catálogo de teste e o modelo falso e chama `POST /analyses`."""
    client = make_client(tmp_path, fake, settings=settings)
    return client.post("/analyses", json={"text": text, "language": language}, headers=headers)
