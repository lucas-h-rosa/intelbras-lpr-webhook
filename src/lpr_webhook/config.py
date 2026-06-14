"""Leitura e validação das variáveis de ambiente do projeto.

Este é o único módulo que chama `os.getenv()` para configuração da aplicação
(a exceção são as credenciais do PostgreSQL, lidas por `database.py`, que
tratamos separadamente por serem sensíveis e específicas da camada de dados).
Centralizar a leitura aqui significa que o resto do código nunca lida com
strings de ambiente cruas — só recebe um `AppConfig` já validado."""

import ipaddress
import logging
import os
from dataclasses import dataclass, field
from typing import List, Optional

logger = logging.getLogger("LPR_WEBHOOK.config")


@dataclass
class AppConfig:
    """Configuração resolvida da aplicação, pronta para uso. Nenhum campo
    aqui é uma string bruta de `.env`: portas já são `int`, IPs já foram
    validados. Ver `load_config()` para a validação de cada campo."""

    webhook_port: int
    webhook_host: str
    frontend_allowed_ips: List[str] = field(default_factory=list)


def _read_port(key, mandatory=False):
    """Lê uma variável de ambiente e valida que é um número de porta válido
    (1-65535). Retorna None em qualquer caso de erro — quem chama decide se
    isso é fatal (`mandatory=True`) ou apenas ausente."""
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
    """Converte a string `FRONTEND_ALLOWED_IPS` (IPs/redes separados por
    vírgula) numa lista validada. Entradas inválidas são descartadas com um
    aviso em vez de derrubar a inicialização — um IP digitado errado não
    deveria impedir o servidor de subir, só reduzir a allowlist efetiva."""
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
            logger.warning(f"Ignorando entrada inválida em FRONTEND_ALLOWED_IPS: {item}")
    return valid


def load_config() -> Optional[AppConfig]:
    """Monta a configuração da aplicação a partir do ambiente (`os.environ`,
    já populado pelo `load_dotenv()` que `main.py` chama antes desta função).
    Retorna `None` se `WEBHOOK_PORT` — a única variável realmente obrigatória
    — estiver ausente ou inválida; `main.py` trata esse `None` como motivo
    para encerrar o processo em vez de subir com uma config incompleta."""
    webhook_port = _read_port("WEBHOOK_PORT", mandatory=True)
    if webhook_port is None:
        return None

    webhook_host = os.getenv("WEBHOOK_HOST", "127.0.0.1").strip() or "127.0.0.1"
    frontend_allowed_ips = _parse_allowed_ips(os.getenv("FRONTEND_ALLOWED_IPS", ""))

    return AppConfig(
        webhook_port=webhook_port,
        webhook_host=webhook_host,
        frontend_allowed_ips=frontend_allowed_ips,
    )
