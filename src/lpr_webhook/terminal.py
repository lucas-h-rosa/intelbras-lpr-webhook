"""Saída de terminal com Rich: banner inicial, resumo de configuração e
mensagem de "pronto" com as URLs do serviço. Fica separado do logging_setup.py
porque é apresentação/UX de boot, não um registro de eventos da aplicação."""

from rich.console import Console
from rich.panel import Panel
from rich.table import Table

console = Console()

CAMERA_ROUTES = [
    "/NotificationInfo/TollgateInfo",
    "/NotificationInfo/KeepAlive",
    "/NotificationInfo/DeviceInfo",
    "/Notification/TollgateInfo",
    "/Notification/KeepAlive",
    "/Notification/DeviceInfo",
]


def print_banner():
    console.print(
        Panel.fit(
            "[bold cyan]INTELBRAS LPR WEBHOOK[/bold cyan]\n"
            "[dim]Receives plate reads, serves the dashboard and the REST API[/dim]",
            border_style="cyan",
        )
    )


def print_startup_summary(config):
    table = Table(title="Startup Configuration", show_header=False, box=None, padding=(0, 2))
    table.add_column(style="bold")
    table.add_column()

    table.add_row("Webhook port", str(config.webhook_port))
    table.add_row("Webhook host (informational)", config.webhook_host)

    if config.frontend_allowed_ips:
        allowed = ", ".join(config.frontend_allowed_ips)
    else:
        allowed = "all IPs (unrestricted)"
    table.add_row("Dashboard access", allowed)

    console.print(table)


def print_ready(local_ip, port):
    host = local_ip or "localhost"

    table = Table(title="Server Ready", show_header=True, header_style="bold green")
    table.add_column("Service")
    table.add_column("URL")

    table.add_row("Dashboard", f"http://{host}:{port}/")
    table.add_row("API", f"http://{host}:{port}/api/records")
    for route in CAMERA_ROUTES:
        table.add_row("Webhook", f"http://{host}:{port}{route}")

    console.print(table)
