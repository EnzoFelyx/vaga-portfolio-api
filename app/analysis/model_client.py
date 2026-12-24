"""Contrato com o modelo de IA: resposta esperada e interface do cliente.

Nesta etapa só existe o modelo falso (nos testes). O cliente real vem na etapa 5.
"""

from typing import Annotated, Protocol

from fastapi import Depends
from pydantic import BaseModel, ConfigDict, Field, ValidationError

from app.analysis.schemas import Status
from app.catalog.schemas import Language


class ModelRequirement(BaseModel):
    """Um requisito segundo o modelo. Não existe campo de link: o link vem do catálogo."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    requirement: str = Field(min_length=1)
    status: Status
    evidence_id: str | None = None
    excerpt: str | None = None


class ModelResponse(BaseModel):
    """Resposta inteira do modelo, fechada: campo desconhecido é erro."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    requirements: list[ModelRequirement]


class InvalidModelResponseError(ValueError):
    """A resposta do modelo não segue o schema. Não carrega o conteúdo recebido."""


def parse_model_response(raw: str) -> ModelResponse:
    """Valida o JSON devolvido pelo modelo."""
    try:
        return ModelResponse.model_validate_json(raw)
    except ValidationError:
        raise InvalidModelResponseError("Resposta do modelo fora do schema") from None


class ModelClient(Protocol):
    """Cliente do modelo. Devolve o JSON bruto, que `parse_model_response` valida."""

    async def analyze(self, *, job_text: str, language: Language) -> str: ...


class ModelClientNotConfiguredError(RuntimeError):
    """Ainda não há cliente real; a etapa 5 o liga."""


def get_model_client() -> ModelClient:
    """Dependência do FastAPI. Os testes a trocam por `app.dependency_overrides`."""
    raise ModelClientNotConfiguredError("Cliente do modelo ainda não configurado")


ModelClientDep = Annotated[ModelClient, Depends(get_model_client)]
