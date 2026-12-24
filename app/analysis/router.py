"""Rota da análise: compara a vaga com o portfólio."""

from http import HTTPStatus

from fastapi import APIRouter, Request, Response

from app.analysis.model_client import ModelClientDep
from app.analysis.schemas import AnalysisRequest, AnalysisResponse, AvailabilityResponse
from app.analysis.service import analyze_job
from app.catalog.loader import CatalogDep
from app.config import SettingsDep
from app.errors.schemas import ErrorResponse
from app.region.policy import ServedRegionDep, request_is_served

router = APIRouter(tags=["analysis"])


@router.get("/analyses/availability")
async def get_availability(
    request: Request, response: Response, settings: SettingsDep
) -> AvailabilityResponse:
    """Avisa antes de a pessoa colar a vaga. O navegador precisa chamar a API direto: um
    intermediário trocaria o país da pessoa pelo do servidor. A resposta muda por pessoa, então
    nada pode ficar em cache."""
    response.headers["Cache-Control"] = "no-store"
    return AvailabilityResponse(
        available=request_is_served(request, allow_any_country=settings.allow_any_country)
    )


@router.post(
    "/analyses",
    responses={
        status: {"model": ErrorResponse, "description": description}
        for status, description in {
            HTTPStatus.FORBIDDEN: "Análise não disponível no país da pessoa",
            HTTPStatus.UNPROCESSABLE_CONTENT: "Texto da vaga ou idioma inválido",
            HTTPStatus.BAD_GATEWAY: "Resposta do modelo recusada ou fora do formato",
            HTTPStatus.SERVICE_UNAVAILABLE: "Serviço de análise indisponível",
            HTTPStatus.GATEWAY_TIMEOUT: "A análise passou do tempo limite",
        }.items()
    },
)
async def create_analysis(
    payload: AnalysisRequest, catalog: CatalogDep, client: ModelClientDep, _: ServedRegionDep
) -> AnalysisResponse:
    return await analyze_job(payload, catalog, client)
