"""Saída de terminal com Rich: banner inicial, resumo de configuração e
mensagem de "pronto" com as URLs do serviço. Fica separado do logging_setup.py
porque é apresentação/UX de boot, não um registro de eventos da aplicação."""

from rich.console import Console
from rich.panel import Panel
from rich.table import Table

# Console único e compartilhado: reaproveitar a mesma instância evita que o
# Rich detecte a largura do terminal repetidamente e mantém a formatação
# consistente entre as três chamadas de print_* abaixo.
console = Console()

# Lista replicada das rotas registradas em routes/camera.py (não importamos
# de lá para não acoplar apresentação de terminal à camada HTTP). Se um novo
# prefixo/endpoint de câmera for adicionado nas rotas, atualize aqui também.
CAMERA_ROUTES = [
    "/NotificationInfo/TollgateInfo",
    "/NotificationInfo/KeepAlive",
    "/NotificationInfo/DeviceInfo",
    "/Notification/TollgateInfo",
    "/Notification/KeepAlive",
    "/Notification/DeviceInfo",
]


def print_banner():
    """Imprime o painel de abertura do servidor. É a primeira coisa que
    aparece no terminal, antes até do logging estar configurado — por isso
    não usa o logger, só o Console do Rich diretamente."""
    console.print(
        Panel.fit(
            "[bold cyan]INTELBRAS LPR WEBHOOK[/bold cyan]\n"
            "[dim]Recebe leituras de placa, serve o dashboard e a API REST[/dim]",
            border_style="cyan",
        )
    )


def print_startup_summary(config):
    """Imprime uma tabela com a configuração efetivamente carregada
    (porta, host informativo, allowlist do dashboard). Serve para o operador
    conferir de relance, ao ligar o servidor, se o `.env` foi lido como
    esperado — sem precisar abrir o arquivo de log."""
    table = Table(title="Configuração Inicial", show_header=False, box=None, padding=(0, 2))
    table.add_column(style="bold")
    table.add_column()

    table.add_row("Porta do webhook", str(config.webhook_port))
    table.add_row("Host do webhook (informativo)", config.webhook_host)

    if config.frontend_allowed_ips:
        allowed = ", ".join(config.frontend_allowed_ips)
    else:
        allowed = "todos os IPs (sem restrição)"
    table.add_row("Acesso ao dashboard", allowed)

    console.print(table)


def print_ready(local_ip, port):
    """Imprime a tabela final de boot com as URLs prontas para uso: o
    dashboard, a API e cada uma das rotas de webhook que a câmera pode
    chamar. `local_ip` pode ser `None` (rede indisponível), caso em que
    caímos para `localhost` como um valor sempre válido para copiar/colar."""
    host = local_ip or "localhost"

    table = Table(title="Servidor Pronto", show_header=True, header_style="bold green")
    table.add_column("Serviço")
    table.add_column("URL")

    table.add_row("Dashboard", f"http://{host}:{port}/")
    table.add_row("API", f"http://{host}:{port}/api/records")
    for route in CAMERA_ROUTES:
        table.add_row("Webhook", f"http://{host}:{port}{route}")

    console.print(table)
