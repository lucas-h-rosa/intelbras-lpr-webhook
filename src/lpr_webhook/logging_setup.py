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
    """Filtro de logging que passa toda mensagem por `_fix_mojibake` antes
    dela chegar em qualquer handler. Um `Filter` (em vez de fazer isso em
    cada `logger.info(...)` chamado pelo projeto) garante que a correção
    acontece uma única vez, num só lugar, para qualquer mensagem logada."""

    def filter(self, record):
        if isinstance(record.msg, str):
            record.msg = _fix_mojibake(record.msg)
        return True


class _JsonFormatter(logging.Formatter):
    """Formata cada registro de log como uma linha JSON independente
    (formato "JSON Lines"): cada `logger.info/warning/error(...)` chamado em
    qualquer lugar do projeto vira exatamente uma linha no arquivo, sem
    misturar múltiplas mensagens no mesmo objeto JSON. Isso é o que permite
    `grep`/parsear o arquivo linha por linha sem precisar de um parser de
    JSON multi-linha."""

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
    """Configura o logger raiz do projeto (`LPR_WEBHOOK`) com dois handlers —
    console via Rich e arquivo JSON Lines — e retorna a instância pronta para
    uso. Todo módulo do projeto usa `logging.getLogger("LPR_WEBHOOK.<algo>")`,
    e por padrão do `logging` esses loggers filhos propagam para este logger
    raiz, herdando os mesmos handlers automaticamente.

    A checagem `if logger.handlers` no início torna a função idempotente:
    como o Flask em modo debug pode reimportar módulos, e os testes também
    chamam isso, sem essa guarda cada handler seria duplicado a cada chamada
    e cada log apareceria repetido N vezes."""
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
