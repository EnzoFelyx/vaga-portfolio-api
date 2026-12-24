"""Contrato com o modelo de IA: pedido, resposta esperada e interface do cliente.

O cliente real fica em `gemini_client.py`; os testes usam o modelo falso.
"""

from dataclasses import dataclass
from typing import Annotated, Protocol

from fastapi import Depends, Request
from pydantic import BaseModel, ConfigDict, Field, ValidationError

from app.analysis.schemas import Status
from app.errors.exceptions import InvalidModelResponseError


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


def parse_model_response(raw: str) -> ModelResponse:
    """Valida o JSON devolvido pelo modelo. O erro não carrega o conteúdo recebido."""
    try:
        return ModelResponse.model_validate_json(raw)
    except ValidationError:
        pass
    # Fora do `except`: o `ValidationError` guarda a resposta do modelo (`input_value`).
    raise InvalidModelResponseError("Resposta do modelo fora do schema")


@dataclass(frozen=True)
class ModelRequest:
    """Tudo que o pedido ao modelo precisa, já montado.

    `instructions` e `catalog` formam o prefixo estável (instrução de sistema, que o provedor
    pode reaproveitar do cache); a vaga só aparece em `job_message`, no fim.
    """

    instructions: str
    catalog: str
    job_message: str
    response_schema: dict[str, object]


@dataclass(frozen=True)
class TokenUsage:
    """Tokens de uma chamada. `input_tokens` não inclui os lidos do cache; `output_tokens` não
    inclui o raciocínio."""

    input_tokens: int
    output_tokens: int
    reasoning_tokens: int = 0
    cache_read_tokens: int = 0


@dataclass(frozen=True)
class ModelOutput:
    """Texto devolvido pelo modelo (JSON bruto, que `parse_model_response` valida) e o uso."""

    text: str
    usage: TokenUsage


class DiscardedResponseError(InvalidModelResponseError):
    """Resposta recusada, cortada ou sem texto. Leva só o uso, porque os tokens são cobrados."""

    def __init__(self, usage: TokenUsage) -> None:
        super().__init__("Resposta do modelo descartada")
        self.usage = usage


class ModelClient(Protocol):
    """Cliente do modelo.

    Falhas do provedor saem como `ModelTimeoutError`, `ModelUnavailableError` ou
    `InvalidModelResponseError` (`DiscardedResponseError` quando o uso é conhecido).
    """

    async def analyze(self, request: ModelRequest) -> ModelOutput: ...


class ModelClientNotConfiguredError(RuntimeError):
    """A API não ligou o cliente do modelo (a partida cria o cliente real)."""


def get_model_client(request: Request) -> ModelClient:
    """Dependência do FastAPI: entrega o cliente criado na partida.

    Os testes a trocam por `app.dependency_overrides`.
    """
    client: ModelClient | None = getattr(request.app.state, "model_client", None)
    if client is None:
        raise ModelClientNotConfiguredError("Cliente do modelo não configurado")
    return client


ModelClientDep = Annotated[ModelClient, Depends(get_model_client)]
