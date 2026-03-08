"""Ponto de entrada do serviço: carrega o ambiente, inicializa o banco e sobe o servidor."""

import os
import sys

# O código da aplicação vive em src/ (layout "src-layout"); adiciona ao path
# para que "python main.py" funcione sem precisar instalar o pacote.
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "src"))

from dotenv import load_dotenv
from waitress import serve

from lpr_webhook import create_app, database
from lpr_webhook.config import load_config
from lpr_webhook.logging_setup import configure_logging
from lpr_webhook.network import get_local_ip
from lpr_webhook.services.image_cleanup import cleanup_old_images
from lpr_webhook.sync import start_database_sync_thread

BASE_DIR = os.path.dirname(os.path.abspath(__file__))


def main():
    load_dotenv(os.path.join(BASE_DIR, ".env"))

    logger = configure_logging(os.path.join(BASE_DIR, "logs"))
    logger.info("=" * 60)
    logger.info(" " * 16 + "INTELBRAS LPR WEBHOOK")
    logger.info("=" * 60)

    logger.info("[1/4] Carregando configuração...")
    config = load_config()
    if config is None:
        logger.error("WEBHOOK_PORT é obrigatório para iniciar o servidor.")
        sys.exit(1)

    if config.frontend_allowed_ips:
        logger.info(f"Frontend restrito a {len(config.frontend_allowed_ips)} IP(s)/rede(s)")
    else:
        logger.warning("Frontend liberado para todos os IPs (FRONTEND_ALLOWED_IPS não definido)")

    logger.info("[2/4] Inicializando banco (PostgreSQL com fallback SQLite)...")
    try:
        database.initialize_database(os.path.join(BASE_DIR, "storage"))
        database.create_tables()
    except Exception as exc:
        logger.error(f"Falha ao inicializar banco: {exc}", exc_info=True)
        sys.exit(1)

    try:
        promoted, migrated = database.try_promote_to_postgres_and_migrate()
        if promoted:
            logger.info("Banco promovido para PostgreSQL na inicialização")
        if migrated > 0:
            logger.info(f"Migração inicial: {migrated} registro(s) local(is) migrado(s)")
    except Exception as exc:
        logger.warning(f"Não foi possível promover/migrar banco na inicialização: {exc}")

    logger.info("[3/4] Preparando aplicação web...")
    app = create_app(config)

    cleanup_old_images(os.path.join(app.static_folder, "captures"))
    start_database_sync_thread(config.db_sync_interval_seconds)

    logger.info("[4/4] Iniciando servidor...")
    logger.info("=" * 60)
    logger.info(" " * 9 + "SERVIDOR INICIADO COM SUCESSO")
    logger.info("=" * 60)

    local_ip = get_local_ip() or "localhost"
    logger.info(f"Frontend: http://{local_ip}:{config.webhook_port}/")
    logger.info(f"API: http://{local_ip}:{config.webhook_port}/api/records")
    logger.info(f"Webhook: http://{local_ip}:{config.webhook_port}/NotificationInfo/TollgateInfo")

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
        logger.info("Encerrando servidor...")
        sys.exit(0)
    except Exception as exc:
        logger.error(f"Erro fatal no servidor: {exc}", exc_info=True)
        sys.exit(1)


if __name__ == "__main__":
    main()
