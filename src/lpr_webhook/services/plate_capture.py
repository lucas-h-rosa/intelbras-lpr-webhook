"""Processamento de uma leitura recebida da câmera LPR: valida, deduplica,
persiste e salva a imagem de captura em disco quando presente."""

import base64
import logging
import os
import uuid
from datetime import datetime, timedelta

from ..models import PlateReading

logger = logging.getLogger("LPR_WEBHOOK.plate_capture")

# Leituras da mesma placa dentro dessa janela são consideradas duplicadas
# (a câmera costuma reenviar o mesmo evento algumas vezes seguidas).
_DUPLICATE_WINDOW_SECONDS = 30

# Abaixo desse tamanho o payload de imagem é tratado como inválido/corrompido.
_MIN_IMAGE_BYTES = 1000


def _decode_image(raw_content):
    if not raw_content.startswith("data:image/"):
        return base64.b64decode(raw_content)
    encoded = raw_content.split(",")[1] if "," in raw_content else raw_content
    return base64.b64decode(encoded)


def _save_capture_image(captures_dir, record, plate, timestamp, image_bytes):
    os.makedirs(captures_dir, exist_ok=True)
    timestamp_str = timestamp.strftime("%Y%m%d_%H%M%S")
    filename = f"{record.id}-{plate}-{timestamp_str}-{uuid.uuid4().hex[:8]}.jpg"
    absolute_path = os.path.join(captures_dir, filename)

    with open(absolute_path, "wb") as file:
        file.write(image_bytes)

    return os.path.join("captures", filename)


def save_plate_reading(session, payload, captures_dir):
    """Persiste uma leitura de placa a partir do payload bruto do webhook Intelbras.
    Retorna o registro criado ou None se a leitura foi ignorada (inválida/duplicada)."""
    try:
        if not payload or not isinstance(payload, dict):
            logger.error("Received invalid or empty payload")
            return None

        picture = payload.get("Picture", {})
        plate_info = picture.get("Plate", {})
        vehicle_info = picture.get("Vehicle", {})
        snap_info = picture.get("SnapInfo", {})

        plate = plate_info.get("PlateNumber")
        plate_color = plate_info.get("PlateColor", "N/A")
        vehicle_color = vehicle_info.get("VehicleColor", "N/A")

        if not plate or not isinstance(plate, str) or len(plate.strip()) < 3:
            logger.warning(f"Invalid or missing plate number: {plate}")
            return None

        plate = plate.strip().upper()

        camera_time = snap_info.get("AccurateTime")
        timestamp = datetime.now()
        if camera_time and isinstance(camera_time, str):
            try:
                timestamp = datetime.strptime(camera_time.split(".")[0], "%Y-%m-%d %H:%M:%S")
            except ValueError:
                pass

        duplicate_limit = timestamp - timedelta(seconds=_DUPLICATE_WINDOW_SECONDS)
        existing = (
            session.query(PlateReading)
            .filter(PlateReading.plate == plate, PlateReading.timestamp >= duplicate_limit)
            .first()
        )
        if existing:
            logger.info(f"Duplicate read ignored: plate={plate}")
            return None

        record = PlateReading(
            plate=plate,
            plate_color=plate_color,
            vehicle_color=vehicle_color,
            confidence=plate_info.get("Confidence"),
            timestamp=timestamp,
        )
        session.add(record)
        session.commit()
        session.refresh(record)

        image_data = picture.get("NormalPic", {}) or picture.get("VehiclePic", {})
        image_content = image_data.get("Content") if isinstance(image_data, dict) else None

        if image_content and isinstance(image_content, str):
            try:
                image_bytes = _decode_image(image_content)
                if len(image_bytes) >= _MIN_IMAGE_BYTES:
                    record.image_path = _save_capture_image(captures_dir, record, plate, timestamp, image_bytes)
                    session.commit()
                else:
                    logger.warning(f"Capture image too small ({len(image_bytes)} bytes), ignoring")
            except Exception as exc:
                logger.error(f"Error processing capture image: {exc}")

        logger.info(f"Plate reading saved: plate={plate}, vehicle_color={vehicle_color}")
        return record

    except Exception as exc:
        logger.error(f"Error saving plate reading: {exc}", exc_info=True)
        session.rollback()
        return None
