"""Ponto de entrada do serviço: carrega o ambiente, inicializa o banco e sobe o servidor."""

import os
import sys

# O código da aplicação vive em src/ (layout "src-layout"); adiciona ao path
# para que "python main.py" funcione sem precisar instalar o pacote.
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "src"))

from dotenv import load_dotenv
from rich.traceback import install as install_rich_traceback
from waitress import serve

from lpr_webhook import create_app, database
from lpr_webhook.config import load_config
from lpr_webhook.logging_setup import configure_logging
from lpr_webhook.network import get_local_ip
from lpr_webhook.services.image_cleanup import cleanup_old_images
from lpr_webhook.terminal import print_banner, print_ready, print_startup_summary

BASE_DIR = os.path.dirname(os.path.abspath(__file__))


def main():
    install_rich_traceback(show_locals=False)
    print_banner()

    load_dotenv(os.path.join(BASE_DIR, ".env"))
    logger = configure_logging(os.path.join(BASE_DIR, "logs"))

    logger.info("Loading configuration...")
    config = load_config()
    if config is None:
        logger.error("WEBHOOK_PORT is required to start the server.")
        sys.exit(1)

    if config.frontend_allowed_ips:
        logger.info(f"Dashboard restricted to {len(config.frontend_allowed_ips)} IP(s)/network(s)")
    else:
        logger.warning("Dashboard is open to all IPs (FRONTEND_ALLOWED_IPS not set)")

    print_startup_summary(config)

    logger.info("Connecting to PostgreSQL...")
    try:
        database.initialize_database()
        database.create_tables()
    except Exception as exc:
        logger.error(f"Failed to initialize the database: {exc}", exc_info=True)
        sys.exit(1)

    logger.info("Building Flask application...")
    app = create_app(config)

    cleanup_old_images(os.path.join(app.static_folder, "captures"))

    local_ip = get_local_ip()
    print_ready(local_ip, config.webhook_port)
    logger.info("Server starting")

    cpu_count = os.cpu_count() or 4
    waitress_threads = max(8, cpu_count * 4)

    try:
        serve(
            app,
            host="0.0.0.0",
            port=config.webhook_port,
            threads=waitress_threads,
            connection_limit=1000,
            cleanup_interval=10,
            channel_timeout=120,
        )
    except KeyboardInterrupt:
        logger.info("Shutting down server...")
        sys.exit(0)
    except Exception as exc:
        logger.error(f"Fatal server error: {exc}", exc_info=True)
        sys.exit(1)


if __name__ == "__main__":
    main()
