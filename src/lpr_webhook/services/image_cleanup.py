"""Limpeza de imagens de captura antigas para não deixar o disco crescer sem limite."""

import logging
import os
import time

logger = logging.getLogger("LPR_WEBHOOK.image_cleanup")


def cleanup_old_images(directory, days=15):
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
            logger.info(f"Automatic cleanup: removed {removed} old capture image(s)")

    except Exception as exc:
        logger.error(f"Error cleaning up capture images: {exc}", exc_info=True)
