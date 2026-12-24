"""Modelo de IA falso: devolve um JSON fixo (ou levanta um erro) e guarda os pedidos."""

from app.analysis.model_client import ModelOutput, ModelRequest, TokenUsage

DEFAULT_USAGE = TokenUsage(
    input_tokens=100, output_tokens=50, cache_read_tokens=2000, cache_write_tokens=0
)


class FakeModelClient:
    """Implementa o Protocol `ModelClient` sem rede."""

    def __init__(
        self,
        raw_json: str = "",
        *,
        usage: TokenUsage = DEFAULT_USAGE,
        error: Exception | None = None,
    ) -> None:
        self._raw_json = raw_json
        self._usage = usage
        self._error = error
        self.requests: list[ModelRequest] = []

    async def analyze(self, request: ModelRequest) -> ModelOutput:
        self.requests.append(request)
        if self._error is not None:
            raise self._error
        return ModelOutput(text=self._raw_json, usage=self._usage)
