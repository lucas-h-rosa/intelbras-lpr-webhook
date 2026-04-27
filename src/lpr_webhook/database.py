"""Camada de banco de dados: conexão exclusiva com PostgreSQL (sem fallback local)."""

import logging
import os
from typing import Optional
from urllib.parse import quote_plus

from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker

from .models import Base

logger = logging.getLogger("LPR_WEBHOOK.database")

_engine = None
_session_factory = None


def _build_url_from_parts() -> Optional[str]:
    host = os.getenv("POSTGRES_HOST", "").strip()
    port = os.getenv("POSTGRES_PORT", "").strip()
    database_name = os.getenv("POSTGRES_DB", "").strip()
    user = os.getenv("POSTGRES_USER", "").strip()
    password = os.getenv("POSTGRES_PASSWORD", "")

    if not (host and port and database_name and user):
        return None

    user_encoded = quote_plus(user)
    db_encoded = quote_plus(database_name)
    if password:
        password_encoded = quote_plus(password)
        return f"postgresql://{user_encoded}:{password_encoded}@{host}:{port}/{db_encoded}"
    return f"postgresql://{user_encoded}@{host}:{port}/{db_encoded}"


def get_database_url() -> Optional[str]:
    full_url = os.getenv("DATABASE_URL", "").strip()
    if full_url:
        if full_url.startswith("postgresql"):
            return full_url
        logger.error("DATABASE_URL is set but is not a PostgreSQL URL")
        return None
    return _build_url_from_parts()


def _format_error(exc) -> str:
    # Traduz erros comuns do driver Postgres para uma mensagem acionável,
    # em vez do traceback cru do psycopg2.
    def _friendly_message(error_text):
        if not error_text:
            return None
        text_lower = error_text.lower()
        if "password authentication failed" in text_lower or "authentication failed" in text_lower:
            return "PostgreSQL authentication failed (check POSTGRES_USER and POSTGRES_PASSWORD in .env)."
        if "connection refused" in text_lower:
            return "could not connect to PostgreSQL (check host/port and whether the service is running)."
        if "database" in text_lower and "does not exist" in text_lower:
            return "the configured database does not exist (check POSTGRES_DB)."
        if "no pg_hba.conf entry" in text_lower:
            return "PostgreSQL access denied by a pg_hba.conf rule for this host/user."
        return None

    try:
        error_text = str(exc)
    except Exception:
        error_text = repr(exc)

    return _friendly_message(error_text) or error_text


def initialize_database():
    """Cria a engine PostgreSQL e testa a conexão. Sem fallback: falha rápido se indisponível."""
    global _engine, _session_factory

    url = get_database_url()
    if not url:
        raise RuntimeError(
            "PostgreSQL is not configured. Set DATABASE_URL or "
            "POSTGRES_HOST/POSTGRES_PORT/POSTGRES_DB/POSTGRES_USER/POSTGRES_PASSWORD in .env"
        )

    engine = create_engine(
        url,
        connect_args={"options": "-c client_encoding=UTF8"},
        pool_size=10,
        max_overflow=20,
        pool_pre_ping=True,
        echo=False,
    )

    try:
        with engine.connect() as connection:
            connection.execute(text("SELECT 1")).fetchone()
    except Exception as exc:
        raise RuntimeError(f"Could not connect to PostgreSQL: {_format_error(exc)}") from exc

    _engine = engine
    _session_factory = sessionmaker(autocommit=False, autoflush=False, bind=engine)
    logger.info("Connected to PostgreSQL")
    return engine


def create_tables():
    if _engine is None:
        raise RuntimeError("Database engine is not initialized")
    Base.metadata.create_all(bind=_engine)


def new_session():
    if _session_factory is None:
        raise RuntimeError("Database session factory is not initialized")
    return _session_factory()
