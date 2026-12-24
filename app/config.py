"""Configuração da API, lida do ambiente num lugar só."""

from typing import Annotated
from urllib.parse import urlsplit

from fastapi import Depends, Request
from pydantic import SecretStr, ValidationError, ValidationInfo, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

DEFAULT_MODEL = "gemini-3.5-flash-lite"
PRODUCTION = "production"
# Só nestes ambientes `ALLOW_ANY_COUNTRY` vale; qualquer outro nome (inclusive typo) bloqueia.
LOCAL_ENVIRONMENTS = frozenset({"development", "test"})


class Settings(BaseSettings):
    """Variáveis de ambiente da API. Falta de variável obrigatória derruba a partida."""

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    # Endereço do site que pode chamar a API (usado no CORS).
    allowed_origin: str
    # Chave da API do Gemini. `SecretStr` impede que ela apareça em `repr` e em logs.
    gemini_api_key: SecretStr
    # Modelo fixado na configuração; as opções do pedido foram escolhidas para ele.
    gemini_model: str = DEFAULT_MODEL
    # `production` (padrão) ou outro nome, como `development`.
    environment: str = PRODUCTION
    # Libera a análise sem checar o país (testes locais). Só vale fora de produção.
    allow_any_country: bool = False

    @field_validator("gemini_api_key")
    @classmethod
    def _check_api_key(cls, value: SecretStr) -> SecretStr:
        if not value.get_secret_value().strip():
            raise ValueError("chave vazia")
        return value

    @field_validator("allow_any_country")
    @classmethod
    def _check_country_bypass(cls, value: bool, info: ValidationInfo) -> bool:
        # `environment` é declarado antes, então já está em `info.data` (ausente se inválido).
        if value and info.data.get("environment") not in LOCAL_ENVIRONMENTS:
            raise ValueError("só vale em ambiente local")
        return value

    @field_validator("environment")
    @classmethod
    def _normalize_environment(cls, value: str) -> str:
        return value.strip().lower()

    @field_validator("allowed_origin")
    @classmethod
    def _check_origin(cls, value: str) -> str:
        """Exige `http(s)://host[:porta]` sem barra final nem curinga."""
        parts = urlsplit(value)
        is_origin = (
            parts.scheme in ("http", "https")
            and bool(parts.hostname)
            and value == f"{parts.scheme}://{parts.netloc}"
        )
        if not is_origin:
            raise ValueError("origem inválida")
        return value


class ConfigError(RuntimeError):
    """Configuração inválida. A mensagem cita só os nomes das variáveis, nunca valores."""


def load_settings() -> Settings:
    """Lê o ambiente e valida. O erro nomeia as variáveis com problema, sem mostrar valores."""
    try:
        return Settings()
    except ValidationError as error:
        names = sorted({str(item["loc"][0]).upper() for item in error.errors() if item["loc"]})
        raise ConfigError(f"Configuração inválida: {', '.join(names)}") from None


def get_settings(request: Request) -> Settings:
    """Dependência do FastAPI: entrega a configuração carregada na partida."""
    settings: Settings = request.app.state.settings
    return settings


SettingsDep = Annotated[Settings, Depends(get_settings)]
