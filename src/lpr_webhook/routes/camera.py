"""Endpoints chamados pela própria câmera Intelbras (função Push).

A documentação oficial é inconsistente quanto ao prefixo das rotas: os
exemplos de código usam `/NotificationInfo/...`, mas as tabelas de glossário
registram `/Notification/...` (sem o sufixo "Info"). Na prática o firmware
envia para `/NotificationInfo/...`, mas registramos os dois prefixos aqui
para não arriscar um 404 em algum modelo/firmware que use a outra forma."""

import logging
import os

from flask import Blueprint, current_app, jsonify, request

from .. import database
from ..services.plate_capture import save_plate_reading

logger = logging.getLogger("LPR_WEBHOOK.routes.camera")

camera_bp = Blueprint("camera", __name__)


def _extract_ack_fields(payload):
    """Extrai `DeviceID` e `PlateNumber` do payload bruto da câmera, para uso
    na resposta de confirmação. Feito à parte de `save_plate_reading` porque
    a resposta HTTP precisa desses campos mesmo quando a leitura é
    descartada internamente (placa inválida, duplicada etc.) — o `ack` é uma
    confirmação de recebimento do webhook, não do resultado do processamento."""
    picture = (payload or {}).get("Picture", {})
    plate_number = picture.get("Plate", {}).get("PlateNumber")
    device_id = picture.get("SnapInfo", {}).get("DeviceID")
    return device_id, plate_number


def _handle_camera_webhook(payload, source):
    """Processa um evento de câmera (hoje só usado por `TollgateInfo`):
    persiste a leitura via `save_plate_reading` e monta a resposta de
    confirmação. Sempre responde `HTTP 200`, mesmo em payload ausente ou
    leitura inválida — devolver um erro HTTP faria a câmera reenviar o
    mesmo evento indefinidamente (é o comportamento documentado da função
    Push), então preferimos aceitar e descartar internamente a entrar num
    loop de reenvio."""
    if not payload:
        logger.warning(f"Webhook {source} recebido sem payload JSON válido")
        return jsonify({"Result": False, "Message": "Missing JSON payload"}), 200

    device_id, plate_number = _extract_ack_fields(payload)

    session = database.new_session()
    try:
        captures_dir = os.path.join(current_app.static_folder, "captures")
        save_plate_reading(session, payload, captures_dir)
    finally:
        session.close()

    # Contrato oficial da câmera: objeto plano com Result/DeviceID/PlateNumber.
    # AllowUser/BlockUser/OpenStrobe são omitidos porque este projeto não
    # controla catracas/portões (a doc recomenda omitir quando não usado).
    ack = {"Result": True}
    if device_id:
        ack["DeviceID"] = device_id
    if plate_number:
        ack["PlateNumber"] = plate_number

    return jsonify(ack), 200


@camera_bp.route("/NotificationInfo/TollgateInfo", methods=["POST"])
@camera_bp.route("/Notification/TollgateInfo", methods=["POST"])
def tollgate_info():
    """Endpoint principal: recebe um evento de leitura de placa. Registrado
    duas vezes (dois decorators) para aceitar ambos os prefixos de rota que
    a documentação da câmera usa — ver o comentário no topo do arquivo."""
    try:
        payload = request.get_json(silent=True)
        return _handle_camera_webhook(payload, source="TollgateInfo")
    except Exception as exc:
        logger.error(f"Erro ao processar TollgateInfo: {exc}", exc_info=True)
        return jsonify({"Result": False, "Message": "Internal error"}), 200


@camera_bp.route("/NotificationInfo/KeepAlive", methods=["POST"])
@camera_bp.route("/Notification/KeepAlive", methods=["POST"])
def keep_alive():
    """Heartbeat periódico do dispositivo. Não persistimos nada — só
    confirmamos o recebimento. Se a câmera parar de mandar isso por 3 ciclos
    seguidos (15 min, no intervalo recomendado pela documentação), é ela
    quem decide gerar um alarme; este projeto não monitora isso ativamente."""
    # Contrato oficial: corpo vazio confirma o heartbeat.
    return jsonify({}), 200


@camera_bp.route("/NotificationInfo/DeviceInfo", methods=["POST"])
@camera_bp.route("/Notification/DeviceInfo", methods=["POST"])
def device_info():
    """Metadados do dispositivo (nome, modelo, IP, MAC...), enviados no
    primeiro contato e sempre que algo mudar nessas informações. Apenas
    logamos para fins de diagnóstico — não há tabela própria para isso,
    já que o projeto não precisa rastrear o histórico de dispositivos."""
    try:
        payload = request.get_json(silent=True) or {}
        device_name = payload.get("DeviceName", "desconhecido")
        device_id = payload.get("DeviceID", "desconhecido")
        logger.info(f"DeviceInfo recebido: {device_name} (ID: {device_id})")
    except Exception as exc:
        logger.error(f"Erro ao processar DeviceInfo: {exc}", exc_info=True)

    return jsonify({"Result": True, "Message": "Success"}), 200
