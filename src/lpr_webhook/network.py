"""Utilitários de rede: IP local da máquina, IP do cliente e checagem de
allowlist. Puras funções sem estado — cada uma recebe o que precisa como
argumento em vez de ler `request`/config globalmente, o que as deixa fáceis
de testar isoladamente (ver os testes manuais descritos no README)."""

import ipaddress
import socket
from typing import Iterable, Optional


def get_local_ip() -> Optional[str]:
    """Descobre o IP da máquina na rede local abrindo um socket UDP "fake"
    para um endereço externo (8.8.8.8, o DNS público do Google) — nenhum
    pacote chega a ser enviado de fato (é UDP e não fazemos `send`), só
    usamos `connect()` para o SO escolher qual interface/IP local seria
    usado para essa rota. É um truque padrão para descobrir o IP de saída
    sem depender de bibliotecas externas ou de configuração manual de
    interface. Retorna `None` se não houver rede disponível (ex.: offline);
    quem chama usa isso só para exibir uma URL amigável no terminal."""
    try:
        sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        sock.connect(("8.8.8.8", 80))
        ip = sock.getsockname()[0]
        sock.close()
        return ip
    except Exception:
        return None


def get_client_ip(request) -> str:
    """Extrai o IP real do cliente HTTP, considerando que a aplicação pode
    estar atrás de um proxy/load balancer: nesse caso `request.remote_addr`
    seria o IP do proxy, não do cliente, então priorizamos o primeiro IP do
    header `X-Forwarded-For` quando presente. O prefixo `::ffff:` aparece em
    endereços IPv4 mapeados para IPv6 (comum quando o servidor escuta em
    `::`/dual-stack) e é removido para que a comparação em `is_ip_allowed`
    funcione com listas configuradas em IPv4 puro."""
    forwarded = request.headers.get("X-Forwarded-For", "")
    ip = forwarded.split(",")[0].strip() if forwarded else (request.remote_addr or "")
    if ip.startswith("::ffff:"):
        ip = ip.replace("::ffff:", "")
    return ip


def is_ip_allowed(client_ip: str, allowed_ips: Iterable[str]) -> bool:
    """Verifica se `client_ip` está na allowlist, aceitando tanto IPs
    individuais (`"192.168.1.10"`) quanto faixas CIDR (`"192.168.1.0/24"`)
    na mesma lista. Usada por `routes/web.py` para proteger o acesso ao
    dashboard — não confunda com autenticação: é um filtro de rede, não de
    usuário/senha."""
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
            # Entradas inválidas já foram filtradas por config.py, mas se
            # alguma passar, ignoramos essa entrada específica em vez de
            # derrubar a checagem inteira.
            continue

    return False
