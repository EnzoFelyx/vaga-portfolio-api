"""Configuração de teste: chave de mentira, nunca uma chave de verdade."""

from pydantic import SecretStr

from app.config import Settings

ALLOWED_ORIGIN = "https://site.example"
FAKE_API_KEY = "sk-ant-chave-de-mentira-so-para-teste"


def fake_settings(allowed_origin: str = ALLOWED_ORIGIN) -> Settings:
    return Settings(allowed_origin=allowed_origin, anthropic_api_key=SecretStr(FAKE_API_KEY))
