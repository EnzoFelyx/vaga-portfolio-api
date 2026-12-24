"""Rota da análise: compara a vaga com o portfólio."""

from http import HTTPStatus

from fastapi import APIRouter

from app.analysis.model_client import ModelClientDep
from app.analysis.schemas import AnalysisRequest, AnalysisResponse
from app.analysis.service import analyze_job
from app.catalog.loader import CatalogDep
from app.errors.schemas import ErrorResponse

router = APIRouter(tags=["analysis"])


@router.post(
    "/analyses",
    responses={
        status: {"model": ErrorResponse, "description": description}
        for status, description in {
            HTTPStatus.UNPROCESSABLE_CONTENT: "Texto da vaga ou idioma inválido",
            HTTPStatus.BAD_GATEWAY: "Resposta do modelo recusada ou fora do formato",
            HTTPStatus.SERVICE_UNAVAILABLE: "Serviço de análise indisponível",
            HTTPStatus.GATEWAY_TIMEOUT: "A análise passou do tempo limite",
        }.items()
    },
)
async def create_analysis(
    payload: AnalysisRequest, catalog: CatalogDep, client: ModelClientDep
) -> AnalysisResponse:
    return await analyze_job(payload, catalog, client)
