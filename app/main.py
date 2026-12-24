"""Ponto de entrada da API."""

from fastapi import FastAPI

from app.config import Settings, load_settings
from app.health.router import router as health_router


def create_app(settings: Settings | None = None) -> FastAPI:
    """Monta a API. Sem `settings`, lê do ambiente e recusa ligar se faltar variável."""
    app = FastAPI(title="vaga-portfolio-api")
    app.state.settings = settings if settings is not None else load_settings()
    app.include_router(health_router)
    return app
