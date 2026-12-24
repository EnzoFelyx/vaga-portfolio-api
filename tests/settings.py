"""Configuração de teste: chave de mentira, nunca uma chave de verdade."""

from pydantic import SecretStr

from app.config import Settings

ALLOWED_ORIGIN = "https://site.example"
FAKE_API_KEY = "chave-de-mentira-so-para-teste"


def fake_settings(
    allowed_origin: str = ALLOWED_ORIGIN, *, allow_any_country: bool = True
) -> Settings:
    """Por padrão libera o país (ambiente `development`), para os testes não precisarem do
    cabeçalho; os testes de região passam `allow_any_country=False`."""
    return Settings(
        allowed_origin=allowed_origin,
        gemini_api_key=SecretStr(FAKE_API_KEY),
        environment="development" if allow_any_country else "production",
        allow_any_country=allow_any_country,
    )
