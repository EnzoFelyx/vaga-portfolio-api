import logging
from collections.abc import Iterator

import pytest

from app.logging_setup import configure_app_logging

OTHER_LOGGERS = ["google_genai", "httpx2", "httpx", "uvicorn"]


@pytest.fixture
def app_logger(monkeypatch: pytest.MonkeyPatch) -> Iterator[logging.Logger]:
    """Logger `app` como num processo novo: sem nível e sem handler."""
    logger = logging.getLogger("app")
    level = logger.level
    monkeypatch.setattr(logger, "handlers", [])
    logger.setLevel(logging.NOTSET)
    yield logger
    logger.setLevel(level)


def test_liga_o_info_do_app_com_um_handler_so(
    app_logger: logging.Logger, monkeypatch: pytest.MonkeyPatch
) -> None:
    # O pytest põe os handlers dele na raiz; o uvicorn deixa a raiz vazia.
    monkeypatch.setattr(logging.getLogger(), "handlers", [])

    configure_app_logging()
    configure_app_logging()

    assert logging.getLogger("app.analysis.service").isEnabledFor(logging.INFO)
    assert len(app_logger.handlers) == 1


def test_nao_soma_handler_quando_a_raiz_ja_tem_um(
    app_logger: logging.Logger, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(logging.getLogger(), "handlers", [logging.NullHandler()])

    configure_app_logging()

    assert app_logger.handlers == []


def test_respeita_o_nivel_ja_escolhido(app_logger: logging.Logger) -> None:
    app_logger.setLevel(logging.WARNING)

    configure_app_logging()

    assert app_logger.level == logging.WARNING


def test_nao_mexe_no_nivel_de_outras_bibliotecas(app_logger: logging.Logger) -> None:
    before = [logging.getLogger(name).level for name in OTHER_LOGGERS]
    root_before = logging.getLogger().level

    configure_app_logging()

    assert [logging.getLogger(name).level for name in OTHER_LOGGERS] == before
    assert logging.getLogger().level == root_before
