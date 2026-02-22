"""Thread de segundo plano que tenta promover o banco ativo para PostgreSQL
e migrar os registros locais, caso o serviço tenha iniciado em SQLite."""

import logging
import threading
import time

from . import database

logger = logging.getLogger("LPR_WEBHOOK.sync")


def _sync_loop(interval_seconds):
    while True:
        time.sleep(interval_seconds)
        try:
            promoted, migrated = database.try_promote_to_postgres_and_migrate()
            if promoted:
                logger.info("Sincronização: banco ativo alterado para PostgreSQL")
            if migrated > 0:
                logger.info(f"Sincronização: {migrated} registro(s) local(is) migrado(s)")
        except Exception as exc:
            logger.error(f"Erro no monitor de sincronização do banco: {exc}")


def start_database_sync_thread(interval_seconds):
    thread = threading.Thread(target=_sync_loop, args=(interval_seconds,), daemon=True)
    thread.start()
    return thread
