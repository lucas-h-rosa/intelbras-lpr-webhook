"""Limpeza de imagens de captura antigas para não deixar o disco crescer sem
limite. Chamada uma vez no boot do servidor (ver `main.py`) — não há uma
thread agendada rodando isso periodicamente, porque o volume de capturas de
uma câmera LPR é baixo o suficiente para não precisar de mais que isso."""

import logging
import os
import time

logger = logging.getLogger("LPR_WEBHOOK.image_cleanup")


def cleanup_old_images(directory, days=15):
    """Remove de `directory` todo arquivo cuja data de modificação seja mais
    antiga que `days` dias. Os metadados da leitura continuam no banco
    mesmo depois da imagem ser removida — só o arquivo em disco some,
    então `PlateReading.image_path` de registros antigos passa a apontar
    para um arquivo inexistente (o frontend já trata isso mostrando "Sem
    foto" quando a imagem não carrega). Qualquer erro durante a limpeza é
    logado, não propagado: isso nunca deveria impedir o servidor de subir."""
    try:
        if not os.path.exists(directory):
            return

        now = time.time()
        limit = now - (days * 86400)
        removed = 0

        for filename in os.listdir(directory):
            full_path = os.path.join(directory, filename)
            if os.path.isfile(full_path) and os.path.getmtime(full_path) < limit:
                os.remove(full_path)
                removed += 1

        if removed > 0:
            logger.info(f"Limpeza automática: {removed} imagem(ns) antiga(s) removida(s)")

    except Exception as exc:
        logger.error(f"Erro na limpeza de imagens de captura: {exc}", exc_info=True)
