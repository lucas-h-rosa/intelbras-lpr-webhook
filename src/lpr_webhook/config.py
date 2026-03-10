"""Leitura e validação das variáveis de ambiente do projeto."""

import ipaddress
import logging
import os
from dataclasses import dataclass, field
from typing import List, Optional

logger = logging.getLogger("LPR_WEBHOOK.config")


@dataclass
class AppConfig:
    webhook_port: int
    webhook_host: str
    frontend_allowed_ips: List[str] = field(default_factory=list)
    db_sync_interval_seconds: int = 30


def _read_port(key, mandatory=False):
    value = os.getenv(key, "").strip()
    if not value:
        if mandatory:
            logger.error(f"{key} não definido no .env")
        return None

    try:
        port = int(value)
    except ValueError:
        logger.error(f"Porta inválida em {key}='{value}'")
        return None

    if port < 1 or port > 65535:
        logger.error(f"Porta inválida em {key}='{value}'")
        return None

    return port


def _parse_allowed_ips(raw):
    candidates = [item.strip() for item in raw.split(",") if item.strip()]
    valid = []
    for item in candidates:
        try:
            if "/" in item:
                ipaddress.ip_network(item, strict=False)
            else:
                ipaddress.ip_address(item)
            valid.append(item)
        except ValueError:
            logger.warning(f"FRONTEND_ALLOWED_IPS inválido ignorado: {item}")
    return valid


def _read_sync_interval():
    raw = os.getenv("DB_SYNC_INTERVAL_SECONDS", "30").strip()
    try:
        interval = int(raw)
    except ValueError:
        interval = 30
    return max(10, interval)


def load_config() -> Optional[AppConfig]:
    """Monta a configuração da aplicação a partir do ambiente. Retorna None se algo obrigatório faltar."""
    webhook_port = _read_port("WEBHOOK_PORT", mandatory=True)
    if webhook_port is None:
        return None

    webhook_host = os.getenv("WEBHOOK_HOST", "127.0.0.1").strip() or "127.0.0.1"
    frontend_allowed_ips = _parse_allowed_ips(os.getenv("FRONTEND_ALLOWED_IPS", ""))
    db_sync_interval_seconds = _read_sync_interval()

    return AppConfig(
        webhook_port=webhook_port,
        webhook_host=webhook_host,
        frontend_allowed_ips=frontend_allowed_ips,
        db_sync_interval_seconds=db_sync_interval_seconds,
    )
