"""Modelo de IA falso para os testes: devolve um JSON fixo e guarda as chamadas."""

from app.catalog.schemas import Language


class FakeModelClient:
    """Implementa o Protocol `ModelClient` sem rede."""

    def __init__(self, raw_json: str) -> None:
        self._raw_json = raw_json
        self.calls: list[tuple[str, Language]] = []

    async def analyze(self, *, job_text: str, language: Language) -> str:
        self.calls.append((job_text, language))
        return self._raw_json
