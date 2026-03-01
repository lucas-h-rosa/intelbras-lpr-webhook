"""Endpoints chamados pela própria câmera Intelbras (função Push)."""

import logging
import os

from flask import Blueprint, current_app, jsonify, request

from .. import database
from ..services.plate_capture import save_plate_reading

logger = logging.getLogger("LPR_WEBHOOK.routes.camera")

camera_bp = Blueprint("camera", __name__)

# Resposta que a câmera espera para considerar o evento entregue com sucesso.
CAMERA_ACK_RESPONSE = {"Response": {"Status": 0, "Message": "Success"}}


def _handle_camera_webhook(payload, source):
    if not payload:
        logger.warning(f"Webhook {source} recebido sem payload JSON válido")
        return jsonify(CAMERA_ACK_RESPONSE), 200

    session = database.new_session()
    try:
        captures_dir = os.path.join(current_app.static_folder, "captures")
        save_plate_reading(session, payload, captures_dir)
    finally:
        session.close()

    return jsonify(CAMERA_ACK_RESPONSE), 200


@camera_bp.route("/NotificationInfo/TollgateInfo", methods=["POST"])
def tollgate_info():
    try:
        payload = request.get_json(silent=True)
        return _handle_camera_webhook(payload, source="TollgateInfo")
    except Exception as exc:
        logger.error(f"Erro no TollgateInfo: {exc}", exc_info=True)
        return jsonify(CAMERA_ACK_RESPONSE), 200


@camera_bp.route("/NotificationInfo/KeepAlive", methods=["POST"])
def keep_alive():
    return jsonify(CAMERA_ACK_RESPONSE), 200


@camera_bp.route("/NotificationInfo/DeviceInfo", methods=["POST"])
def device_info():
    try:
        payload = request.get_json(silent=True) or {}
        device_name = payload.get("DeviceName", "N/A")
        device_id = payload.get("DeviceID", "N/A")
        logger.info(f"DeviceInfo: {device_name} (ID: {device_id})")
    except Exception as exc:
        logger.error(f"Erro no DeviceInfo: {exc}", exc_info=True)

    return jsonify({"Result": True, "Message": "Success"}), 200
