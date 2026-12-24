"""Configuração da API, lida do ambiente num lugar só."""

from typing import Annotated
from urllib.parse import urlsplit

from fastapi import Depends, Request
from pydantic import ValidationError, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Variáveis de ambiente da API. Falta de variável obrigatória derruba a partida."""

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    # Endereço do site que pode chamar a API (usado no CORS).
    allowed_origin: str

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
