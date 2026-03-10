"""Utilitários de rede: IP local da máquina, IP do cliente e checagem de allowlist."""

import ipaddress
import socket
from typing import Iterable, Optional


def get_local_ip() -> Optional[str]:
    try:
        sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        sock.connect(("8.8.8.8", 80))
        ip = sock.getsockname()[0]
        sock.close()
        return ip
    except Exception:
        return None


def get_client_ip(request) -> str:
    forwarded = request.headers.get("X-Forwarded-For", "")
    ip = forwarded.split(",")[0].strip() if forwarded else (request.remote_addr or "")
    if ip.startswith("::ffff:"):
        ip = ip.replace("::ffff:", "")
    return ip


def is_ip_allowed(client_ip: str, allowed_ips: Iterable[str]) -> bool:
    allowed_ips = list(allowed_ips)
    if not allowed_ips:
        # Lista vazia = sem restrição configurada, libera todo mundo.
        return True

    if not client_ip:
        return False

    try:
        ip_obj = ipaddress.ip_address(client_ip)
    except ValueError:
        return False

    for item in allowed_ips:
        try:
            if "/" in item:
                if ip_obj in ipaddress.ip_network(item, strict=False):
                    return True
            elif ip_obj == ipaddress.ip_address(item):
                return True
        except ValueError:
            continue

    return False
