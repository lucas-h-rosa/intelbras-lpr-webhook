"""Camada de banco de dados: conexão exclusiva com PostgreSQL, sem fallback
local. Este módulo é o único lugar do projeto que sabe como montar a
connection string e como abrir/testar a conexão; o resto do código só chama
`new_session()` e recebe uma sessão SQLAlchemy pronta para uso.

O estado da engine/sessionmaker fica em variáveis de módulo (`_engine`,
`_session_factory`) porque só existe uma conexão ativa por processo — não há
necessidade de encapsular isso numa classe quando um módulo já se comporta
como singleton em Python (importado uma vez, reutilizado em todo lugar)."""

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
    """Monta a connection string do PostgreSQL a partir das variáveis
    `POSTGRES_HOST/PORT/DB/USER/PASSWORD`. Retorna `None` se alguma variável
    obrigatória estiver faltando — usado como alternativa ao `DATABASE_URL`
    quando o operador prefere configurar campo a campo em vez de uma URL
    única."""
    host = os.getenv("POSTGRES_HOST", "").strip()
    port = os.getenv("POSTGRES_PORT", "").strip()
    database_name = os.getenv("POSTGRES_DB", "").strip()
    user = os.getenv("POSTGRES_USER", "").strip()
    password = os.getenv("POSTGRES_PASSWORD", "")

    if not (host and port and database_name and user):
        return None

    # quote_plus escapa caracteres especiais (@, :, /, espaço) que apareceriam
    # em usuário/senha e quebrariam o parsing da URL se inseridos crus.
    user_encoded = quote_plus(user)
    db_encoded = quote_plus(database_name)
    if password:
        password_encoded = quote_plus(password)
        return f"postgresql://{user_encoded}:{password_encoded}@{host}:{port}/{db_encoded}"
    return f"postgresql://{user_encoded}@{host}:{port}/{db_encoded}"


def get_database_url() -> Optional[str]:
    """Resolve a URL de conexão do PostgreSQL: `DATABASE_URL` tem prioridade
    quando definida (útil em produção/containers, onde a URL já vem pronta
    do provedor); caso contrário, monta a partir das variáveis `POSTGRES_*`."""
    full_url = os.getenv("DATABASE_URL", "").strip()
    if full_url:
        if full_url.startswith("postgresql"):
            return full_url
        logger.error("DATABASE_URL está definido, mas não é uma URL do PostgreSQL")
        return None
    return _build_url_from_parts()


def _decode_error_bytes(payload):
    """Tenta decodificar os bytes brutos de um `UnicodeDecodeError` em
    algumas codificações comuns. O psycopg2 costuma disparar esse erro
    quando o PostgreSQL responde com uma mensagem de erro localizada
    (acentuada) em Latin-1/cp1252 antes da negociação de `client_encoding`
    completar — sem isso, o operador via só "'utf-8' codec can't decode
    byte..." em vez do motivo real da falha de conexão."""
    if not isinstance(payload, (bytes, bytearray)):
        return None
    for encoding in ("utf-8", "latin-1", "cp1252"):
        try:
            return bytes(payload).decode(encoding)
        except Exception:
            continue
    return None


def _friendly_message(error_text):
    """Reconhece os motivos mais comuns de falha de conexão com o
    PostgreSQL e devolve uma frase acionável em português, em vez do texto
    cru (muitas vezes técnico e em inglês) que vem do driver."""
    if not error_text:
        return None

    text_lower = error_text.lower()
    if (
        "autenticação do tipo senha falhou" in text_lower
        or "password authentication failed" in text_lower
        or "authentication failed" in text_lower
    ):
        return "falha de autenticação no PostgreSQL (verifique POSTGRES_USER e POSTGRES_PASSWORD no .env)."
    if "connection refused" in text_lower or "não foi possível conectar" in text_lower:
        return "não foi possível conectar ao PostgreSQL (verifique host/porta e se o serviço está ativo)."
    if "database" in text_lower and "does not exist" in text_lower:
        return "o banco de dados configurado não existe (verifique POSTGRES_DB)."
    if "no pg_hba.conf entry" in text_lower:
        return "acesso ao PostgreSQL negado por regra de pg_hba.conf para este host/usuário."
    return None


def _format_error(exc) -> str:
    """Traduz exceções comuns do driver `psycopg2` (senha errada, host
    inacessível, banco inexistente, erro de decodificação da resposta do
    servidor etc.) para uma frase acionável em vez do traceback cru — é essa
    mensagem que aparece no log de erro quando a inicialização do banco
    falha, então vale a pena ser específico."""
    if isinstance(exc, UnicodeDecodeError):
        # A mensagem padrão de UnicodeDecodeError não inclui o texto real
        # que falhou ao decodificar, só a posição do byte problemático —
        # `exc.object` guarda os bytes originais, então tentamos recuperá-los
        # em outra codificação antes de desistir e mostrar algo genérico.
        decoded = _decode_error_bytes(getattr(exc, "object", None))
        friendly = _friendly_message(decoded)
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

    friendly = _friendly_message(error_text)
    if friendly:
        return friendly

    if "utf-8" in error_text and "codec can't decode" in error_text:
        return "falha ao decodificar a resposta do PostgreSQL (verifique se o host/porta apontam para um servidor PostgreSQL real)."
    return error_text


def initialize_database():
    """Cria a engine do PostgreSQL e testa a conexão com um `SELECT 1`
    imediatamente — não esperamos até a primeira requisição real para
    descobrir que o banco está inacessível. Se a conexão falhar por qualquer
    motivo, levanta `RuntimeError` (com a mensagem já traduzida por
    `_format_error`) e não deixa a engine/sessionmaker em estado parcial;
    `main.py` trata essa exceção como fatal e encerra o processo.

    `pool_pre_ping=True` faz o SQLAlchemy testar cada conexão do pool antes
    de reutilizá-la, evitando erros de "conexão fechada pelo servidor" em
    conexões que ficaram ociosas por muito tempo (comum com PostgreSQL
    gerenciado, que costuma derrubar conexões inativas)."""
    global _engine, _session_factory

    url = get_database_url()
    if not url:
        raise RuntimeError(
            "PostgreSQL não está configurado. Defina DATABASE_URL ou "
            "POSTGRES_HOST/POSTGRES_PORT/POSTGRES_DB/POSTGRES_USER/POSTGRES_PASSWORD no .env"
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
        raise RuntimeError(f"Não foi possível conectar ao PostgreSQL: {_format_error(exc)}") from exc

    _engine = engine
    _session_factory = sessionmaker(autocommit=False, autoflush=False, bind=engine)
    logger.info("Conectado ao PostgreSQL")
    return engine


def create_tables():
    """Cria as tabelas do schema (via `Base.metadata.create_all`) que ainda
    não existem no banco. É idempotente — rodar de novo num banco que já tem
    as tabelas não faz nada — então é seguro chamar isso toda vez que o
    serviço sobe, sem precisar de um sistema de migrations separado."""
    if _engine is None:
        raise RuntimeError("Engine do banco não inicializada")
    Base.metadata.create_all(bind=_engine)


def new_session():
    """Abre uma nova sessão SQLAlchemy vinculada à engine ativa. Cada
    requisição HTTP que precisa do banco chama isso uma vez e é responsável
    por fechar a sessão no `finally` (ver `routes/camera.py` e
    `routes/api.py`) — sessões não são compartilhadas entre requisições."""
    if _session_factory is None:
        raise RuntimeError("Fábrica de sessões do banco não inicializada")
    return _session_factory()
