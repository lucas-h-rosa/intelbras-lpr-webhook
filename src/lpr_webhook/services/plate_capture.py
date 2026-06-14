"""Processamento de uma leitura recebida da câmera LPR: valida, deduplica,
persiste e salva a imagem de captura em disco quando presente.

É o único módulo que conhece o formato interno do payload `TollgateInfo`
(`Picture.Plate`, `Picture.Vehicle`, `Picture.SnapInfo` etc.) — `routes/camera.py`
só repassa o JSON bruto para cá, sem interpretar nenhum campo."""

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
    """Decodifica o campo `Content` (base64) de `NormalPic`/`VehiclePic`. A
    documentação da câmera não garante um formato único: às vezes vem só o
    base64 puro, às vezes como data URL (`data:image/jpeg;base64,...`) —
    tratamos os dois casos aqui."""
    if not raw_content.startswith("data:image/"):
        return base64.b64decode(raw_content)
    encoded = raw_content.split(",")[1] if "," in raw_content else raw_content
    return base64.b64decode(encoded)


def _save_capture_image(captures_dir, record, plate, timestamp, image_bytes):
    """Grava os bytes da imagem em `captures_dir` com um nome que já
    carrega contexto útil para quem olhar a pasta diretamente (id do
    registro, placa, data/hora) mais um sufixo aleatório curto para evitar
    colisão entre leituras no mesmo segundo. Retorna o caminho *relativo*
    (`captures/arquivo.jpg`), que é o que fica salvo em
    `PlateReading.image_path` — relativo porque a raiz `static/` pode
    mudar entre ambientes, mas o caminho dentro dela não."""
    os.makedirs(captures_dir, exist_ok=True)
    timestamp_str = timestamp.strftime("%Y%m%d_%H%M%S")
    filename = f"{record.id}-{plate}-{timestamp_str}-{uuid.uuid4().hex[:8]}.jpg"
    absolute_path = os.path.join(captures_dir, filename)

    with open(absolute_path, "wb") as file:
        file.write(image_bytes)

    return os.path.join("captures", filename)


def save_plate_reading(session, payload, captures_dir):
    """Persiste uma leitura de placa a partir do payload bruto do webhook
    Intelbras (`TollgateInfo`). Retorna o registro criado, ou `None` se a
    leitura foi descartada — payload inválido, placa ausente/curta demais,
    ou duplicata recente da mesma placa. `None` não é um erro: é o
    funcionamento normal para eventos que não devem virar uma linha nova no
    banco. O fluxo tem três etapas:

    1. Validar e normalizar os campos vindos do payload.
    2. Verificar duplicidade e gravar a linha em `plate_readings`.
    3. Se houver imagem em base64, decodificar e salvar em disco (best
       effort — uma falha aqui não desfaz a leitura já salva no passo 2).
    """
    try:
        if not payload or not isinstance(payload, dict):
            logger.error("Payload inválido ou vazio recebido")
            return None

        picture = payload.get("Picture", {})
        plate_info = picture.get("Plate", {})
        vehicle_info = picture.get("Vehicle", {})
        snap_info = picture.get("SnapInfo", {})

        plate = plate_info.get("PlateNumber")
        plate_color = plate_info.get("PlateColor", "N/A")
        vehicle_color = vehicle_info.get("VehicleColor", "N/A")

        # Menos de 3 caracteres não é uma placa válida em nenhum padrão
        # (Mercosul ou antigo) — filtra ruído/leituras falhas da câmera
        # antes de gastar uma escrita no banco.
        if not plate or not isinstance(plate, str) or len(plate.strip()) < 3:
            logger.warning(f"Placa inválida ou ausente: {plate}")
            return None

        plate = plate.strip().upper()

        # SnapInfo.AccurateTime é o horário real da captura, com precisão de
        # milissegundos ("yyyy-mm-dd hh:mm:ss.sss"); descartamos a parte
        # fracionária porque só precisamos de resolução de segundo aqui.
        # Se o campo vier ausente ou em formato inesperado, usamos o horário
        # do servidor no momento do recebimento como aproximação razoável.
        camera_time = snap_info.get("AccurateTime")
        timestamp = datetime.now()
        if camera_time and isinstance(camera_time, str):
            try:
                timestamp = datetime.strptime(camera_time.split(".")[0], "%Y-%m-%d %H:%M:%S")
            except ValueError:
                pass

        # Deduplicação: a câmera costuma disparar o mesmo evento mais de uma
        # vez em sequência rápida (retry de rede, múltiplos gatilhos etc.).
        # Em vez de exigir um identificador único de evento (que a
        # documentação não garante), tratamos "mesma placa em até 30s" como
        # a mesma leitura.
        duplicate_limit = timestamp - timedelta(seconds=_DUPLICATE_WINDOW_SECONDS)
        existing = (
            session.query(PlateReading)
            .filter(PlateReading.plate == plate, PlateReading.timestamp >= duplicate_limit)
            .first()
        )
        if existing:
            logger.info(f"Leitura duplicada ignorada: placa={plate}")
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
        # refresh() busca o `id` gerado pelo banco (autoincrement), que
        # _save_capture_image usa para nomear o arquivo de imagem.
        session.refresh(record)

        # NormalPic (imagem completa) tem prioridade; cai para VehiclePic se
        # a câmera não mandou a primeira. Ambas são opcionais no payload.
        image_data = picture.get("NormalPic", {}) or picture.get("VehiclePic", {})
        image_content = image_data.get("Content") if isinstance(image_data, dict) else None

        if image_content and isinstance(image_content, str):
            try:
                image_bytes = _decode_image(image_content)
                if len(image_bytes) >= _MIN_IMAGE_BYTES:
                    record.image_path = _save_capture_image(captures_dir, record, plate, timestamp, image_bytes)
                    session.commit()
                else:
                    # Imagem suspeitosamente pequena costuma ser um payload
                    # truncado/corrompido, não uma foto real — descartamos em
                    # vez de salvar um arquivo inútil.
                    logger.warning(f"Imagem muito pequena ({len(image_bytes)} bytes), ignorando")
            except Exception as exc:
                # Falha ao decodificar/salvar a imagem não invalida a
                # leitura: o registro no banco já existe e fica só sem foto.
                logger.error(f"Erro ao processar imagem de captura: {exc}")

        logger.info(f"Leitura de placa salva: placa={plate}, cor_veiculo={vehicle_color}")
        return record

    except Exception as exc:
        logger.error(f"Erro ao salvar leitura de placa: {exc}", exc_info=True)
        session.rollback()
        return None
