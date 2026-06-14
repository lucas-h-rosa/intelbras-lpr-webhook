"""Ponto de entrada do serviço.

Este arquivo fica na raiz do projeto (fora do pacote `src/lpr_webhook/`) de
propósito: é só o "botão de ligar" — resolve o path, carrega o `.env`,
conecta no banco e sobe o servidor Waitress, nessa ordem. Toda a lógica de
negócio (rotas, modelos, serviços) vive no pacote; este módulo apenas orquestra
a sequência de boot e decide o que fazer quando algo obrigatório falha.
"""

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
    """Executa a sequência de boot do servidor, na ordem em que cada etapa
    depende da anterior: instala o traceback bonito do Rich primeiro (para
    que até um erro de configuração já apareça formatado), carrega variáveis
    de ambiente, configura logging, valida a config obrigatória, conecta no
    banco e só então sobe o Flask/Waitress. Qualquer falha em uma etapa
    obrigatória termina o processo com `sys.exit(1)` em vez de deixar o
    serviço rodando pela metade."""
    install_rich_traceback(show_locals=False)
    print_banner()

    # BASE_DIR é a raiz do projeto (onde este arquivo está), não o pacote em
    # src/ — é daqui que .env, logs/ e o servidor Waitress são resolvidos.
    load_dotenv(os.path.join(BASE_DIR, ".env"))
    logger = configure_logging(os.path.join(BASE_DIR, "logs"))

    logger.info("Carregando configuração...")
    config = load_config()
    if config is None:
        # load_config() já logou o motivo específico (ex.: porta ausente/inválida).
        logger.error("WEBHOOK_PORT é obrigatório para iniciar o servidor.")
        sys.exit(1)

    if config.frontend_allowed_ips:
        logger.info(f"Dashboard restrito a {len(config.frontend_allowed_ips)} IP(s)/rede(s)")
    else:
        logger.warning("Dashboard liberado para todos os IPs (FRONTEND_ALLOWED_IPS não definido)")

    print_startup_summary(config)

    logger.info("Conectando ao PostgreSQL...")
    try:
        # Sem fallback: se o PostgreSQL não estiver acessível, o processo
        # encerra aqui em vez de subir servindo um dashboard sem dados.
        database.initialize_database()
        database.create_tables()
    except Exception as exc:
        logger.error(f"Falha ao inicializar o banco de dados: {exc}", exc_info=True)
        sys.exit(1)

    logger.info("Preparando aplicação web...")
    app = create_app(config)

    # Limpeza de imagens antigas roda uma vez no boot, não em loop: é um
    # projeto de baixo volume, não precisa de uma thread dedicada para isso.
    cleanup_old_images(os.path.join(app.static_folder, "captures"))

    local_ip = get_local_ip()
    print_ready(local_ip, config.webhook_port)
    logger.info("Iniciando servidor...")

    # Waitress não tem autoscaling de threads: o número de workers é fixo por
    # processo. Usamos 4 threads por núcleo (mínimo 8) como heurística
    # razoável para uma API que passa a maior parte do tempo esperando I/O
    # (banco de dados), não fazendo cálculo pesado de CPU.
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
