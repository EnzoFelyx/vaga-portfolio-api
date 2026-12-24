"""Rota da análise: compara a vaga com o portfólio."""

from http import HTTPStatus

from fastapi import APIRouter, Request, Response

from app.analysis.model_client import ModelClientDep
from app.analysis.schemas import AnalysisRequest, AnalysisResponse, AvailabilityResponse
from app.analysis.service import analyze_job
from app.captcha.verifier import CaptchaVerifierDep
from app.catalog.loader import CatalogDep
from app.config import SettingsDep
from app.errors.schemas import ErrorResponse
from app.region.policy import ServedRegionDep, request_is_served
from app.usage.service import UsageCounterDep

router = APIRouter(tags=["analysis"])


@router.get("/analyses/availability")
async def get_availability(
    request: Request, response: Response, settings: SettingsDep, usage: UsageCounterDep
) -> AvailabilityResponse:
    """Avisa antes de a pessoa colar a vaga. O navegador precisa chamar a API direto: um
    intermediário trocaria o país da pessoa pelo do servidor. A resposta muda por pessoa, então
    nada pode ficar em cache. O país vem primeiro: bloqueado, nem lê a contagem."""
    response.headers["Cache-Control"] = "no-store"
    if not request_is_served(request, allow_any_country=settings.allow_any_country):
        return AvailabilityResponse(available=False, reason="region")
    if usage is not None and await usage.daily_limit_reached():
        return AvailabilityResponse(available=False, reason="daily_limit")
    return AvailabilityResponse(available=True)


@router.post(
    "/analyses",
    responses={
        status: {"model": ErrorResponse, "description": description}
        for status, description in {
            HTTPStatus.FORBIDDEN: "País não atendido ou captcha não confirmado",
            HTTPStatus.CONTENT_TOO_LARGE: "Corpo do pedido acima do limite",
            HTTPStatus.UNPROCESSABLE_CONTENT: "Texto da vaga ou idioma inválido",
            HTTPStatus.TOO_MANY_REQUESTS: "O visitante usou as análises do dia",
            HTTPStatus.BAD_GATEWAY: "Resposta do modelo recusada ou fora do formato",
            HTTPStatus.SERVICE_UNAVAILABLE: "Serviço indisponível ou teto de análises do dia",
            HTTPStatus.GATEWAY_TIMEOUT: "A análise passou do tempo limite",
        }.items()
    },
)
async def create_analysis(
    payload: AnalysisRequest,
    request: Request,
    catalog: CatalogDep,
    client: ModelClientDep,
    usage: UsageCounterDep,
    captcha: CaptchaVerifierDep,
    _: ServedRegionDep,
) -> AnalysisResponse:
    # Ordem: tamanho do corpo, país e texto (antes daqui), captcha, contagem, IA. Pedido recusado
    # no captcha não gasta o limite do visitante nem chama a IA.
    if captcha is not None:
        await captcha.verify(payload.captcha_token)
    # Conta aqui, logo antes da IA, e não num `Depends`: a dependência roda antes de o corpo
    # ser validado, e texto inválido ou país bloqueado não podem gastar a cota. Falha do Gemini
    # conta, porque a chamada já gastou cota do provedor.
    if usage is not None:
        await usage.count(request.headers)
    return await analyze_job(payload, catalog, client)
