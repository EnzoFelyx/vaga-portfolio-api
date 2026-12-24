"""Contrato público da análise: entrada (`POST /analyses`) e saída."""

import unicodedata
from typing import Literal, Self

from pydantic import BaseModel, ConfigDict, Field, SecretStr, field_validator, model_validator
from pydantic_core import PydanticCustomError

from app.catalog.schemas import Language
from app.limits import (
    MAX_CAPTCHA_TOKEN_LENGTH,
    MAX_JOB_TEXT_LENGTH,
    MIN_JOB_TEXT_LENGTH,
    TEXT_TOO_LONG_ERROR_TYPE,
    TEXT_TOO_SHORT_ERROR_TYPE,
)

# Código do status. O site mostra "atende", "atende em parte" ou "não encontrei".
Status = Literal["meets", "partial", "not_found"]


# Controle (Cc) e formatação (Cf): não aparecem na tela, como o espaço de largura zero.
_INVISIBLE_CATEGORIES = frozenset({"Cc", "Cf"})


def _visible_length(text: str) -> int:
    """Tamanho sem caracteres invisíveis nem espaços nas pontas; quebra de linha e tab contam."""
    visible = "".join(
        char
        for char in text
        if char in "\n\t" or unicodedata.category(char) not in _INVISIBLE_CATEGORIES
    )
    return len(visible.strip())


class AvailabilityResponse(BaseModel):
    """Diz se a análise é oferecida no país da pessoa (`GET /analyses/availability`)."""

    available: bool
    # Por que não está disponível: `region` (país) ou `daily_limit` (teto do dia); nulo se está.
    reason: Literal["region", "daily_limit"] | None = None


class AnalysisRequest(BaseModel):
    """Entrada da análise: o texto da vaga e o idioma do catálogo."""

    model_config = ConfigDict(extra="forbid")

    text: str
    language: Language
    # Código do captcha. `SecretStr`: nunca aparece em `repr`, log nem erro. Opcional no
    # contrato; a rota o exige quando o captcha está ligado.
    captcha_token: SecretStr | None = Field(default=None, max_length=MAX_CAPTCHA_TOKEN_LENGTH)

    @field_validator("text")
    @classmethod
    def _check_text(cls, value: str) -> str:
        # O erro nunca leva o texto enviado: o handler só lê o tipo.
        if len(value) > MAX_JOB_TEXT_LENGTH:
            raise PydanticCustomError(TEXT_TOO_LONG_ERROR_TYPE, "texto acima do limite")
        if _visible_length(value) < MIN_JOB_TEXT_LENGTH:
            raise PydanticCustomError(TEXT_TOO_SHORT_ERROR_TYPE, "texto abaixo do mínimo")
        if any(unicodedata.category(char) == "Cs" for char in value):
            # Metade de um emoji cortado: não vira UTF-8 e quebraria a chamada ao modelo.
            raise ValueError("texto com caractere incompleto")
        return value


class RequirementResult(BaseModel):
    """Um requisito da vaga e a prova dele. `not_found` sai sem trecho nem link."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    requirement: str = Field(min_length=1)
    status: Status
    excerpt: str | None = None
    url: str | None = None

    @model_validator(mode="after")
    def _check_proof(self) -> Self:
        has_proof = self.excerpt is not None and self.url is not None
        has_none = self.excerpt is None and self.url is None
        if self.status == "not_found" and not has_none:
            raise ValueError("not_found não leva trecho nem link")
        if self.status != "not_found" and not has_proof:
            raise ValueError("meets e partial levam trecho e link")
        return self


class AnalysisResponse(BaseModel):
    """Saída da análise: um resultado por requisito."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    requirements: list[RequirementResult]
