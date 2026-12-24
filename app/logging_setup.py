"""Log da API: liga o nível INFO só para o código de `app`."""

import logging

APP_LOGGER_NAME = "app"
LOG_FORMAT = "%(levelname)s: %(name)s: %(message)s"


def configure_app_logging() -> None:
    """Faz os registros INFO de `app.*` aparecerem. Pode rodar mais de uma vez.

    O uvicorn só configura os loggers dele. SDK e cliente HTTP ficam no nível padrão: em INFO
    ou DEBUG eles podem registrar o pedido, que tem o texto da vaga.
    """
    logger = logging.getLogger(APP_LOGGER_NAME)
    if logger.level == logging.NOTSET:
        logger.setLevel(logging.INFO)
    # `hasHandlers` olha também a raiz: se ela já tem handler, outro aqui repetiria as linhas.
    if not logger.hasHandlers():
        handler = logging.StreamHandler()
        handler.setFormatter(logging.Formatter(LOG_FORMAT))
        logger.addHandler(handler)
