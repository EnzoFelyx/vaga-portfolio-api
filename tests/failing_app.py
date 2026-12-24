"""API de teste para o uvicorn de verdade: tem uma rota que falha com um texto reconhecível."""

from fastapi import FastAPI

from app.main import create_app
from tests.settings import ALLOWED_ORIGIN, fake_settings

LEAK_ERROR = "texto-da-vaga-que-nao-pode-vazar"


def create_failing_app() -> FastAPI:
    app = create_app(fake_settings(ALLOWED_ORIGIN))

    @app.get("/test/boom")
    async def boom() -> None:
        raise RuntimeError(LEAK_ERROR)

    return app
