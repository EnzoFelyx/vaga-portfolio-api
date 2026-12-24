"""Configuração de teste: valores de mentira, nunca uma chave de verdade, e sem ler o `.env`."""

from pydantic import SecretStr

from app.config import Settings

ALLOWED_ORIGIN = "https://site.example"
FAKE_API_KEY = "chave-de-mentira-so-para-teste"
FAKE_REDIS_URL = "https://redis.example"
FAKE_REDIS_TOKEN = "token-de-mentira-so-para-teste"  # noqa: S105
FAKE_TURNSTILE_KEY = "chave-turnstile-de-mentira-so-para-teste"
FAKE_HMAC_SECRET = "segredo-de-mentira-so-para-teste"  # noqa: S105


def fake_settings(
    allowed_origin: str = ALLOWED_ORIGIN,
    *,
    allow_any_country: bool = True,
    usage: bool = False,
    captcha: bool | None = None,
) -> Settings:
    """Por padrão libera o país (ambiente `development`), para os testes não precisarem do
    cabeçalho; os testes de região passam `allow_any_country=False`. Fora de `development` as
    variáveis da contagem são obrigatórias, então entram (de mentira) com `usage=True` ou
    em produção. A chave do captcha também é obrigatória em produção; em `development` o captcha
    fica desligado, a menos que `captcha=True`. Nunca lê o `.env`."""
    with_usage = usage or not allow_any_country
    captcha = (not allow_any_country) if captcha is None else captcha
    return Settings(
        _env_file=None,
        allowed_origin=allowed_origin,
        gemini_api_key=SecretStr(FAKE_API_KEY),
        environment="development" if allow_any_country else "production",
        allow_any_country=allow_any_country,
        upstash_redis_rest_url=FAKE_REDIS_URL if with_usage else None,
        upstash_redis_rest_token=SecretStr(FAKE_REDIS_TOKEN) if with_usage else None,
        usage_hmac_secret=SecretStr(FAKE_HMAC_SECRET) if with_usage else None,
        turnstile_secret_key=SecretStr(FAKE_TURNSTILE_KEY) if captcha else None,
    )
