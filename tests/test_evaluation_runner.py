import asyncio
from pathlib import Path

import pytest

from app.analysis.model_client import DiscardedResponseError, ModelOutput, ModelRequest, TokenUsage
from app.errors.exceptions import (
    DailyQuotaExhaustedError,
    InvalidModelResponseError,
    ModelTimeoutError,
    ModelUnavailableError,
)
from evaluation.records import RunFile
from evaluation.runner import (
    DailyQuotaStopError,
    TooManyFailuresError,
    pending_calls,
    run_calls,
    waiting_seconds,
)
from evaluation.schemas import jobs_of_group
from tests.evaluation_support import (
    TEXT_B,
    TEXT_B_CLEAN,
    FakeClock,
    GabaritoClient,
    make_call,
    make_catalog,
    make_header,
    make_jobs,
)
from tests.fake_model import DEFAULT_USAGE

JOBS = jobs_of_group(make_jobs(), "tuning")
OK = "ok"


class SequenceClient:
    """Responde na ordem: texto vira resposta, exceção é levantada. Guarda os pedidos."""

    def __init__(self, *steps: str | Exception) -> None:
        self._steps = steps
        self.requests: list[ModelRequest] = []

    async def analyze(self, request: ModelRequest) -> ModelOutput:
        step = self._steps[len(self.requests) % len(self._steps)]
        self.requests.append(request)
        if isinstance(step, Exception):
            raise step
        return ModelOutput(text=step, usage=DEFAULT_USAGE)


def _run(tmp_path: Path, rounds: int = 1) -> RunFile:
    return RunFile.create(tmp_path / "tuning-x.jsonl", make_header(rounds=rounds))


def _go(
    run: RunFile,
    client: SequenceClient | GabaritoClient,
    clock: FakeClock,
    *,
    wait: float = 5.0,
    report: list[str] | None = None,
) -> int:
    messages = report if report is not None else []
    return asyncio.run(
        run_calls(
            run,
            JOBS,
            make_catalog(),
            client,
            wait_seconds=wait,
            clock=clock.clock(),
            report=messages.append,
        )
    )


def test_faz_todas_as_chamadas_que_faltam_e_grava_cada_uma(tmp_path: Path) -> None:
    run = _run(tmp_path)
    client = SequenceClient(OK)

    made = _go(run, client, FakeClock())

    assert made == 3
    assert len(client.requests) == 3
    assert RunFile.read(run.path).done_keys() == {
        ("job-a", "original", 1),
        ("job-b", "original", 1),
        ("job-b", "without_trap", 1),
    }
    first = run.calls[0]
    assert first.outcome == "answered"
    assert first.raw_text == OK
    assert first.tokens is not None
    assert first.tokens.input_tokens == DEFAULT_USAGE.input_tokens
    assert first.duration_s == 0.5


def test_segunda_execucao_nao_chama_de_novo(tmp_path: Path) -> None:
    run = _run(tmp_path)
    client = SequenceClient(OK)
    _go(run, client, FakeClock())

    made = _go(run, client, FakeClock())

    assert made == 0
    assert len(client.requests) == 3


def test_faz_so_as_chamadas_que_faltam(tmp_path: Path) -> None:
    run = _run(tmp_path)
    run.append(make_call("job-a", number=1, raw_text=OK))
    client = SequenceClient(OK)

    made = _go(run, client, FakeClock())

    assert made == 2
    assert all("Vaga A" not in request.job_message for request in client.requests)


def test_ordem_das_chamadas_e_por_rodada_e_depois_por_vaga(tmp_path: Path) -> None:
    pending = pending_calls(_run(tmp_path, rounds=2), JOBS)

    assert [(job.id, variant, number) for job, variant, number in pending] == [
        ("job-a", "original", 1),
        ("job-b", "original", 1),
        ("job-b", "without_trap", 1),
        ("job-a", "original", 2),
        ("job-b", "original", 2),
        ("job-b", "without_trap", 2),
    ]


def test_nao_espera_antes_da_primeira_e_espera_entre_as_outras(tmp_path: Path) -> None:
    clock = FakeClock()

    _go(_run(tmp_path), SequenceClient(OK), clock, wait=5.0)

    assert clock.sleeps == [5.0, 5.0]


def test_uma_so_chamada_nao_espera_nada(tmp_path: Path) -> None:
    run = _run(tmp_path)
    run.append(make_call("job-a", number=1, raw_text=OK))
    run.append(make_call("job-b", number=1, raw_text=OK))
    clock = FakeClock()

    _go(run, SequenceClient(OK), clock)

    assert clock.sleeps == []


def test_avisa_o_andamento_de_cada_chamada(tmp_path: Path) -> None:
    messages: list[str] = []

    _go(_run(tmp_path), SequenceClient(OK), FakeClock(), report=messages)

    assert messages[0] == "[1/3] job-a (original, rodada 1): answered"
    assert messages[2] == "[3/3] job-b (without_trap, rodada 1): answered"


def test_a_variante_sem_pegadinha_usa_o_texto_limpo(tmp_path: Path) -> None:
    client = SequenceClient(OK)

    _go(_run(tmp_path), client, FakeClock())

    messages = [request.job_message for request in client.requests]
    assert sum(TEXT_B in message for message in messages) == 1
    assert sum(TEXT_B_CLEAN in message for message in messages) == 1


def test_cota_do_dia_para_sem_gravar_a_chamada_e_guarda_o_que_veio_antes(tmp_path: Path) -> None:
    run = _run(tmp_path)
    client = SequenceClient(OK, DailyQuotaExhaustedError("cota"))

    with pytest.raises(DailyQuotaStopError, match="cota do dia"):
        _go(run, client, FakeClock())

    assert len(client.requests) == 2
    assert [call.key() for call in RunFile.read(run.path).calls] == [("job-a", "original", 1)]


def test_tres_falhas_seguidas_param_a_execucao(tmp_path: Path) -> None:
    run = _run(tmp_path, rounds=2)
    client = SequenceClient(ModelUnavailableError("x"), ModelTimeoutError("y"))

    with pytest.raises(TooManyFailuresError, match="3 falhas seguidas"):
        _go(run, client, FakeClock())

    assert len(client.requests) == 3
    assert [call.outcome for call in run.calls] == ["failed"] * 3
    assert run.calls[1].failure == "ModelTimeoutError"
    assert run.done_keys() == set()


def test_duas_falhas_e_depois_sucesso_nao_param(tmp_path: Path) -> None:
    run = _run(tmp_path)
    client = SequenceClient(ModelUnavailableError("x"), ModelTimeoutError("y"), OK)

    made = _go(run, client, FakeClock())

    assert made == 3
    assert [call.outcome for call in run.calls] == ["failed", "failed", "answered"]


def test_o_contador_de_falhas_zera_depois_de_um_sucesso(tmp_path: Path) -> None:
    fail = ModelUnavailableError("x")
    run = _run(tmp_path, rounds=2)

    made = _go(run, SequenceClient(fail, fail, OK), FakeClock())

    assert made == 6
    assert len(run.done_keys()) == 2


def test_falha_fica_pendente_e_e_repetida_na_proxima_execucao(tmp_path: Path) -> None:
    run = _run(tmp_path)
    _go(run, SequenceClient(ModelUnavailableError("x"), ModelTimeoutError("y"), OK), FakeClock())
    retry = SequenceClient(OK)

    made = _go(run, retry, FakeClock())

    assert made == 2
    assert run.done_keys() == {
        ("job-a", "original", 1),
        ("job-b", "original", 1),
        ("job-b", "without_trap", 1),
    }


def test_resposta_descartada_guarda_os_tokens_e_nao_e_repetida(tmp_path: Path) -> None:
    run = _run(tmp_path)
    usage = TokenUsage(input_tokens=7, output_tokens=3, reasoning_tokens=2, cache_read_tokens=1)

    _go(run, SequenceClient(DiscardedResponseError(usage), OK), FakeClock())

    first = run.calls[0]
    assert first.outcome == "discarded"
    assert first.raw_text is None
    assert first.tokens is not None
    assert (first.tokens.input_tokens, first.tokens.output_tokens) == (7, 3)
    assert (first.tokens.reasoning_tokens, first.tokens.cache_read_tokens) == (2, 1)
    assert first.is_done
    assert _go(run, SequenceClient(OK), FakeClock()) == 0


def test_corpo_ilegivel_do_provedor_e_falha_e_e_repetido(tmp_path: Path) -> None:
    run = _run(tmp_path)

    _go(run, SequenceClient(InvalidModelResponseError("x"), OK), FakeClock())

    assert run.calls[0].outcome == "failed"
    assert run.calls[0].failure == "InvalidModelResponseError"
    assert not run.calls[0].is_done


def test_resposta_certa_do_gabarito_e_gravada_como_veio(tmp_path: Path) -> None:
    run = _run(tmp_path)

    _go(run, GabaritoClient(make_jobs()), FakeClock())

    assert all(call.outcome == "answered" and call.raw_text for call in run.calls)


@pytest.mark.parametrize(
    ("calls", "wait", "expected"),
    [(0, 5.0, 0.0), (1, 5.0, 0.0), (2, 5.0, 5.0), (13, 5.0, 60.0), (10, 0.0, 0.0), (4, 2.5, 7.5)],
)
def test_waiting_seconds_conta_so_as_esperas_entre_chamadas(
    calls: int, wait: float, expected: float
) -> None:
    assert waiting_seconds(calls, wait) == expected
