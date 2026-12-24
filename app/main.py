"""Ponto de entrada da API."""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.analysis.gemini_client import GeminiModelClient
from app.analysis.router import router as analysis_router
from app.body_limit import BodySizeLimitMiddleware
from app.captcha.verifier import CaptchaVerifier, TurnstileVerifier, expected_hostname
from app.catalog.loader import DEFAULT_CATALOG_PATH, load_catalog
from app.config import Settings, load_settings
from app.errors.handlers import register_error_handlers
from app.errors.middleware import UnexpectedErrorMiddleware
from app.health.router import router as health_router
from app.logging_setup import configure_app_logging
from app.usage.service import UsageCounter
from app.usage.store import UpstashUsageStore

# Métodos e cabeçalhos que o site pode usar; o resto não passa no pré-voo.
CORS_METHODS = ["GET", "POST"]
CORS_HEADERS = ["Content-Type"]


@asynccontextmanager
async def _lifespan(app: FastAPI) -> AsyncIterator[None]:
    """Cria o cliente do modelo uma vez, ao ligar, e o fecha ao desligar."""
    settings: Settings = app.state.settings
    client = GeminiModelClient(
        api_key=settings.gemini_api_key.get_secret_value(), model=settings.gemini_model
    )
    app.state.model_client = client
    store: UpstashUsageStore | None = None
    try:
        credentials = settings.usage_credentials()
        if credentials is not None:
            url, token, secret = credentials
            store = UpstashUsageStore(url, token)
            app.state.usage_counter = UsageCounter(store, secret.get_secret_value())
        yield
    finally:
        await client.aclose()
        captcha: CaptchaVerifier | None = app.state.captcha_verifier
        if captcha is not None:
            await captcha.aclose()
        if store is not None:
            await store.aclose()


def create_app(
    settings: Settings | None = None, catalog_path: Path = DEFAULT_CATALOG_PATH
) -> FastAPI:
    """Monta a API. Recusa ligar se faltar variável ou se o catálogo for inválido."""
    configure_app_logging()
    resolved = settings if settings is not None else load_settings()
    catalog = load_catalog(catalog_path)
    app = FastAPI(title="vaga-portfolio-api", lifespan=_lifespan)
    app.state.settings = resolved
    app.state.catalog = catalog
    # Criado aqui, e não na partida: a falta do verificador com a chave configurada não pode
    # virar "captcha desligado" em silêncio. Só a configuração decide se ele está desligado.
    captcha_secret = resolved.captcha_secret()
    app.state.captcha_verifier = (
        None
        if captcha_secret is None
        else TurnstileVerifier(captcha_secret, expected_hostname(resolved.allowed_origin))
    )
    # O último middleware adicionado fica por fora: o de erro precisa ficar dentro do CORS,
    # para o 500 sair com os cabeçalhos CORS e o `Vary`.
    # O limite do corpo fica dentro dos dois, para o 413 e uma falha dele saírem no formato único.
    app.add_middleware(BodySizeLimitMiddleware)
    app.add_middleware(UnexpectedErrorMiddleware)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=[resolved.allowed_origin],
        allow_methods=CORS_METHODS,
        allow_headers=CORS_HEADERS,
    )
    register_error_handlers(app)
    app.include_router(health_router)
    app.include_router(analysis_router)
    return app
