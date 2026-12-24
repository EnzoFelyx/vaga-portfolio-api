"""Ponto de entrada da API."""

from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.catalog.loader import DEFAULT_CATALOG_PATH, load_catalog
from app.config import Settings, load_settings
from app.errors.handlers import register_error_handlers
from app.errors.middleware import UnexpectedErrorMiddleware
from app.health.router import router as health_router

# Métodos e cabeçalhos que o site pode usar; o resto não passa no pré-voo.
CORS_METHODS = ["GET", "POST"]
CORS_HEADERS = ["Content-Type"]


def create_app(
    settings: Settings | None = None, catalog_path: Path = DEFAULT_CATALOG_PATH
) -> FastAPI:
    """Monta a API. Recusa ligar se faltar variável ou se o catálogo for inválido."""
    resolved = settings if settings is not None else load_settings()
    catalog = load_catalog(catalog_path)
    app = FastAPI(title="vaga-portfolio-api")
    app.state.settings = resolved
    app.state.catalog = catalog
    # O último middleware adicionado fica por fora: o de erro precisa ficar dentro do CORS,
    # para o 500 sair com os cabeçalhos CORS e o `Vary`.
    app.add_middleware(UnexpectedErrorMiddleware)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=[resolved.allowed_origin],
        allow_methods=CORS_METHODS,
        allow_headers=CORS_HEADERS,
    )
    register_error_handlers(app)
    app.include_router(health_router)
    return app
