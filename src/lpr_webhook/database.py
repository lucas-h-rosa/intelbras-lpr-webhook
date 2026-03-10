"""Camada de banco de dados: PostgreSQL como alvo principal, com fallback
automático para SQLite local quando o PostgreSQL está indisponível, e
migração automática dos registros locais assim que ele volta a responder."""

import os
import threading
from datetime import datetime, timedelta
from typing import Optional
from urllib.parse import quote_plus

from sqlalchemy import create_engine, func, text
from sqlalchemy.orm import sessionmaker

from .models import Base, PlateReading

import logging

logger = logging.getLogger("LPR_WEBHOOK.database")

_DB_LOCK = threading.RLock()

_sqlite_path: Optional[str] = None
_database_url: Optional[str] = None
_engine = None
_session_factory = None

_sqlite_engine = None
_postgres_engine = None
_active_mode = "desconhecido"
_example_password_warned = False


def _get_postgres_url():
    global _example_password_warned

    full_url = os.getenv("DATABASE_URL", "").strip()
    if full_url:
        if full_url.startswith("postgresql"):
            return full_url
        logger.error("DATABASE_URL informado, mas não é PostgreSQL")
        return None

    host = os.getenv("POSTGRES_HOST", "").strip()
    port = os.getenv("POSTGRES_PORT", "").strip()
    database_name = os.getenv("POSTGRES_DB", "").strip()
    user = os.getenv("POSTGRES_USER", "").strip()
    password = os.getenv("POSTGRES_PASSWORD", "")

    if not (host and port and database_name and user):
        return None

    if password and password.strip().lower() in {"senha_aqui", "sua_senha_aqui", "changeme", "change_me"}:
        if not _example_password_warned:
            logger.info(
                "POSTGRES_PASSWORD ainda está com valor de exemplo. "
                "Defina a senha real para conectar ao PostgreSQL."
            )
            _example_password_warned = True
        return None

    user_encoded = quote_plus(user)
    db_encoded = quote_plus(database_name)
    if password:
        password_encoded = quote_plus(password)
        return f"postgresql://{user_encoded}:{password_encoded}@{host}:{port}/{db_encoded}"
    return f"postgresql://{user_encoded}@{host}:{port}/{db_encoded}"


def get_database_url():
    return _get_postgres_url()


def get_sqlite_path():
    return _sqlite_path


def get_active_database_mode():
    with _DB_LOCK:
        return _active_mode


def is_postgres_configured():
    return bool(_get_postgres_url())


def _create_sqlite_engine(storage_dir):
    os.makedirs(storage_dir, exist_ok=True)
    sqlite_url = f"sqlite:///{_sqlite_path}"
    return create_engine(
        sqlite_url,
        connect_args={"check_same_thread": False},
        pool_pre_ping=True,
        echo=False,
    )


def _create_postgres_engine(url):
    return create_engine(
        url,
        connect_args={"options": "-c client_encoding=UTF8"},
        pool_size=10,
        max_overflow=20,
        pool_pre_ping=True,
        echo=False,
    )


def _test_engine(target_engine):
    with target_engine.connect() as connection:
        connection.execute(text("SELECT 1")).fetchone()


def _format_error(exc):
    def _decode_error_bytes(payload):
        if not isinstance(payload, (bytes, bytearray)):
            return None
        for encoding in ("utf-8", "latin-1", "cp1252"):
            try:
                return bytes(payload).decode(encoding)
            except Exception:
                continue
        return None

    def _friendly_postgres_message(error_text):
        if not error_text:
            return None

        text_lower = error_text.lower()
        if (
            "autenticação do tipo senha falhou" in text_lower
            or "authentication failed" in text_lower
            or "password authentication failed" in text_lower
        ):
            return (
                "falha de autenticação no PostgreSQL "
                "(verifique POSTGRES_USER e POSTGRES_PASSWORD no .env)."
            )
        if "connection refused" in text_lower or "não foi possível conectar" in text_lower:
            return "não foi possível conectar ao PostgreSQL (verifique host/porta e se o serviço está ativo)."
        if "database" in text_lower and "does not exist" in text_lower:
            return "o banco de dados configurado não existe (verifique POSTGRES_DB)."
        if "no pg_hba.conf entry" in text_lower:
            return "acesso ao PostgreSQL negado por regra de pg_hba.conf para este host/usuário."
        return None

    if isinstance(exc, UnicodeDecodeError):
        decoded = _decode_error_bytes(getattr(exc, "object", None))
        friendly = _friendly_postgres_message(decoded)
        if friendly:
            return friendly
        if decoded:
            return decoded.strip()

    try:
        error_text = str(exc)
    except Exception:
        try:
            error_text = repr(exc)
        except Exception:
            error_text = f"{exc.__class__.__name__} (mensagem indisponível)"

    friendly = _friendly_postgres_message(error_text)
    if friendly:
        return friendly

    if "utf-8" in error_text and "codec can't decode" in error_text:
        return "falha ao decodificar resposta do PostgreSQL."
    return error_text


def test_postgres_connection(target_engine=None):
    try:
        if target_engine is None:
            if _postgres_engine is None:
                return False
            _test_engine(_postgres_engine)
        else:
            _test_engine(target_engine)
        return True
    except Exception as exc:
        logger.warning(f"Falha ao testar conexão PostgreSQL: {_format_error(exc)}")
        return False


def _set_active_engine(new_engine, mode):
    global _engine, _session_factory, _active_mode
    with _DB_LOCK:
        _engine = new_engine
        _session_factory = sessionmaker(autocommit=False, autoflush=False, bind=new_engine)
        _active_mode = mode


def new_session():
    with _DB_LOCK:
        if _session_factory is None:
            raise RuntimeError("Sessão de banco não inicializada")
        factory = _session_factory
    return factory()


def initialize_database(storage_dir):
    """Inicializa SQLite local (sempre disponível) e tenta promover para
    PostgreSQL de imediato se as credenciais estiverem configuradas."""
    global _database_url, _sqlite_engine, _postgres_engine, _sqlite_path

    _sqlite_path = os.path.join(storage_dir, "lpr_local.db")
    _database_url = _get_postgres_url()

    _sqlite_engine = _create_sqlite_engine(storage_dir)
    Base.metadata.create_all(bind=_sqlite_engine)

    if _database_url:
        try:
            _postgres_engine = _create_postgres_engine(_database_url)
            _test_engine(_postgres_engine)
            _set_active_engine(_postgres_engine, "postgres")
            logger.info("Banco ativo inicial: PostgreSQL")
            return _postgres_engine
        except Exception as exc:
            logger.warning(f"PostgreSQL indisponível na inicialização: {_format_error(exc)}")

    _set_active_engine(_sqlite_engine, "sqlite")
    logger.info(f"Banco ativo inicial: SQLite local ({_sqlite_path})")
    return _sqlite_engine


def create_tables():
    with _DB_LOCK:
        if _engine is None:
            raise RuntimeError("Engine ativa não inicializada")
        Base.metadata.create_all(bind=_engine)


def _sync_postgres_sequence(pg_session):
    pg_session.execute(
        text(
            "SELECT setval(pg_get_serial_sequence('plate_readings','id'), "
            "COALESCE((SELECT MAX(id) FROM plate_readings), 1), true)"
        )
    )


def _migrate_sqlite_to_postgres(sqlite_engine, postgres_engine):
    sqlite_session_factory = sessionmaker(autocommit=False, autoflush=False, bind=sqlite_engine)
    pg_session_factory = sessionmaker(autocommit=False, autoflush=False, bind=postgres_engine)

    sqlite_session = sqlite_session_factory()
    pg_session = pg_session_factory()

    try:
        sqlite_rows = sqlite_session.query(PlateReading).order_by(PlateReading.id.asc()).all()
        if not sqlite_rows:
            return 0

        existing_ids = {row_id for (row_id,) in pg_session.query(PlateReading.id).all()}
        migrated = 0

        for row in sqlite_rows:
            target_id = row.id if row.id not in existing_ids else None
            new_record = PlateReading(
                id=target_id,
                plate=row.plate,
                plate_color=row.plate_color,
                vehicle_color=row.vehicle_color,
                image_path=row.image_path,
                confidence=row.confidence,
                timestamp=row.timestamp,
            )
            pg_session.add(new_record)
            pg_session.flush()
            existing_ids.add(new_record.id)
            migrated += 1

        _sync_postgres_sequence(pg_session)
        pg_session.commit()

        sqlite_session.query(PlateReading).delete()
        sqlite_session.commit()

        logger.info(f"Migração SQLite -> PostgreSQL concluída: {migrated} registro(s)")
        return migrated

    except Exception as exc:
        pg_session.rollback()
        sqlite_session.rollback()
        logger.error(f"Erro durante migração SQLite -> PostgreSQL: {_format_error(exc)}")
        return 0

    finally:
        sqlite_session.close()
        pg_session.close()


def try_promote_to_postgres_and_migrate():
    """Se o PostgreSQL estiver acessível e o banco ativo ainda for o SQLite
    local, promove o PostgreSQL a banco ativo e migra os registros pendentes."""
    global _database_url, _postgres_engine

    if _database_url is None:
        _database_url = _get_postgres_url()

    if not _database_url:
        return False, 0

    if _postgres_engine is None:
        try:
            _postgres_engine = _create_postgres_engine(_database_url)
        except Exception as exc:
            logger.warning(f"Falha ao criar engine PostgreSQL: {_format_error(exc)}")
            return False, 0

    try:
        _test_engine(_postgres_engine)
    except Exception as exc:
        logger.warning(f"PostgreSQL ainda indisponível: {_format_error(exc)}")
        return False, 0

    Base.metadata.create_all(bind=_postgres_engine)

    migrated = 0
    if _sqlite_engine is not None:
        migrated = _migrate_sqlite_to_postgres(_sqlite_engine, _postgres_engine)

    promoted = False
    if get_active_database_mode() != "postgres":
        _set_active_engine(_postgres_engine, "postgres")
        promoted = True
        logger.info("Banco ativo alterado para PostgreSQL")

    return promoted, migrated
