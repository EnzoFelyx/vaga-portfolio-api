"""Configuração da API, lida do ambiente num lugar só."""

from typing import Annotated, Self
from urllib.parse import urlsplit

from fastapi import Depends, Request
from pydantic import SecretStr, ValidationError, ValidationInfo, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

DEFAULT_MODEL = "gemini-3.5-flash-lite"
PRODUCTION = "production"
# Só nestes ambientes `ALLOW_ANY_COUNTRY` vale; qualquer outro nome (inclusive typo) bloqueia.
LOCAL_ENVIRONMENTS = frozenset({"development", "test"})


class UsageSettingsError(ValueError):
    """Variáveis da contagem ausentes ou vazias. Guarda só os nomes, nunca valores."""

    def __init__(self, names: list[str]) -> None:
        super().__init__("variáveis da contagem ausentes")
        self.names = names


def _secret_text(value: SecretStr | None) -> str | None:
    return None if value is None else value.get_secret_value()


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
    # Contagem de uso (Redis da Upstash). Obrigatória fora de `LOCAL_ENVIRONMENTS`; em ambiente
    # local, sem as três a contagem fica desligada, e só parte delas é erro.
    upstash_redis_rest_url: str | None = None
    upstash_redis_rest_token: SecretStr | None = None
    usage_hmac_secret: SecretStr | None = None

    def usage_credentials(self) -> tuple[str, SecretStr, SecretStr] | None:
        """URL, token e segredo da contagem, ou `None` se ela está desligada."""
        if (
            self.upstash_redis_rest_url is None
            or self.upstash_redis_rest_token is None
            or self.usage_hmac_secret is None
            or self._missing_usage_names()
        ):
            return None
        return self.upstash_redis_rest_url, self.upstash_redis_rest_token, self.usage_hmac_secret

    def _usage_values(self) -> dict[str, str | None]:
        return {
            "UPSTASH_REDIS_REST_URL": self.upstash_redis_rest_url,
            "UPSTASH_REDIS_REST_TOKEN": _secret_text(self.upstash_redis_rest_token),
            "USAGE_HMAC_SECRET": _secret_text(self.usage_hmac_secret),
        }

    def _missing_usage_names(self) -> list[str]:
        return [name for name, value in self._usage_values().items() if not (value or "").strip()]

    @model_validator(mode="after")
    def _check_usage_settings(self) -> Self:
        missing = self._missing_usage_names()
        is_local = self.environment in LOCAL_ENVIRONMENTS
        # Local: tudo ausente é válido (contagem desligada); só parte delas é erro.
        if missing and not (is_local and len(missing) == len(self._usage_values())):
            raise UsageSettingsError(missing)
        return self

    @field_validator("upstash_redis_rest_url")
    @classmethod
    def _check_redis_url(cls, value: str | None, info: ValidationInfo) -> str | None:
        """Endereço errado derruba a partida: ligada, a API seguiria sem contar nada."""
        url = (value or "").strip()
        if not url:
            return None
        # O token viaja no cabeçalho: fora do ambiente local, só por HTTPS.
        is_local = info.data.get("environment") in LOCAL_ENVIRONMENTS
        parts = urlsplit(url)
        if parts.scheme not in (("https", "http") if is_local else ("https",)):
            raise ValueError("endereço sem HTTPS")
        if not parts.hostname or parts.query or parts.fragment:
            raise ValueError("endereço inválido")
        return url

    @field_validator("upstash_redis_rest_token")
    @classmethod
    def _strip_redis_token(cls, value: SecretStr | None) -> SecretStr | None:
        # Uma quebra de linha colada junto invalidaria o cabeçalho em toda chamada.
        return None if value is None else SecretStr(value.get_secret_value().strip())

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
        names: set[str] = set()
        for item in error.errors():
            if item["loc"]:
                names.add(str(item["loc"][0]).upper())
            usage_error = item.get("ctx", {}).get("error")
            if isinstance(usage_error, UsageSettingsError):
                names.update(usage_error.names)
        names_sorted = sorted(names)
        raise ConfigError(f"Configuração inválida: {', '.join(names_sorted)}") from None


def get_settings(request: Request) -> Settings:
    """Dependência do FastAPI: entrega a configuração carregada na partida."""
    settings: Settings = request.app.state.settings
    return settings


SettingsDep = Annotated[Settings, Depends(get_settings)]
