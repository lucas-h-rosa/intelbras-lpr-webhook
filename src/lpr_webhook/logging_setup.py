"""Configuração central de logging: console colorido via Rich e arquivo
estruturado em JSON Lines (uma linha por evento, fácil de buscar/parsear)."""

import json
import logging
import os
from datetime import datetime, timezone
from logging.handlers import RotatingFileHandler

from rich.logging import RichHandler

LOGGER_NAME = "LPR_WEBHOOK"

_MAX_LOG_FILE_BYTES = 5 * 1024 * 1024  # 5 MB por arquivo
_LOG_FILE_BACKUPS = 5


def _fix_mojibake(text):
    # Alguns campos vindos da câmera (ex.: nome do dispositivo) podem chegar
    # com texto UTF-8 decodificado errado (aparece como "Ã", "Â", "�");
    # aqui tentamos recuperar o texto original.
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


class _JsonFormatter(logging.Formatter):
    """Formata cada registro de log como uma linha JSON independente."""

    def format(self, record):
        payload = {
            "timestamp": datetime.fromtimestamp(record.created, tz=timezone.utc).isoformat(),
            "level": record.levelname,
            "logger": record.name,
            "message": record.getMessage(),
            "module": record.module,
            "function": record.funcName,
            "line": record.lineno,
        }
        if record.exc_info:
            payload["exception"] = self.formatException(record.exc_info)
        return json.dumps(payload, ensure_ascii=False)


def configure_logging(logs_dir):
    """Configura (uma única vez) o logger raiz do projeto e retorna a instância."""
    logger = logging.getLogger(LOGGER_NAME)

    if logger.handlers:
        return logger

    logger.setLevel(logging.INFO)
    logger.propagate = False
    logger.addFilter(_MojibakeFilter())

    # Console: saída colorida e legível, com nível/hora destacados e
    # tracebacks formatados pelo Rich.
    console_handler = RichHandler(
        show_path=False,
        markup=False,
        rich_tracebacks=True,
        tracebacks_show_locals=False,
    )
    console_handler.setLevel(logging.INFO)
    console_handler.setFormatter(logging.Formatter("%(name)s | %(message)s"))
    logger.addHandler(console_handler)

    # Arquivo: JSON Lines, mais fácil de buscar/agregar do que texto livre.
    os.makedirs(logs_dir, exist_ok=True)
    log_file_path = os.path.join(logs_dir, "app.jsonl")
    file_handler = RotatingFileHandler(
        log_file_path,
        maxBytes=_MAX_LOG_FILE_BYTES,
        backupCount=_LOG_FILE_BACKUPS,
        encoding="utf-8",
    )
    file_handler.setLevel(logging.INFO)
    file_handler.setFormatter(_JsonFormatter())
    logger.addHandler(file_handler)

    return logger
