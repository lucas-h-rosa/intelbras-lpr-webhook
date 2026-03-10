"""Configuração central de logging do projeto."""

import logging
import os
import sys

LOGGER_NAME = "LPR_WEBHOOK"

_LOG_FORMAT = "%(asctime)s | %(levelname)s | %(name)s | %(message)s"
_DATE_FORMAT = "%Y-%m-%d %H:%M:%S"


def _fix_mojibake(text):
    # A câmera às vezes envia texto UTF-8 que o Windows console decodifica
    # errado (aparece como "Ã", "Â", "�"); aqui tentamos recuperar o original.
    if not isinstance(text, str) or not any(ch in text for ch in ("Ã", "Â", "�")):
        return text
    try:
        return text.encode("latin-1", errors="ignore").decode("utf-8", errors="ignore")
    except Exception:
        return text


class _MojibakeFilter(logging.Filter):
    def filter(self, record):
        if isinstance(record.msg, str):
            record.msg = _fix_mojibake(record.msg)
        return True


def configure_logging(logs_dir):
    """Configura (uma única vez) o logger raiz do projeto e retorna a instância."""
    logger = logging.getLogger(LOGGER_NAME)

    if logger.handlers:
        return logger

    logger.setLevel(logging.INFO)
    logger.propagate = False
    logger.addFilter(_MojibakeFilter())

    formatter = logging.Formatter(_LOG_FORMAT, datefmt=_DATE_FORMAT)

    console_handler = logging.StreamHandler(sys.stdout)
    console_handler.setFormatter(formatter)
    logger.addHandler(console_handler)

    os.makedirs(logs_dir, exist_ok=True)
    error_log_path = os.path.join(logs_dir, "erros.log")
    file_handler = logging.FileHandler(error_log_path, encoding="utf-8")
    file_handler.setLevel(logging.ERROR)
    file_handler.setFormatter(formatter)
    logger.addHandler(file_handler)

    return logger
