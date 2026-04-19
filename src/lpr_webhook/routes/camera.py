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
    picture = (payload or {}).get("Picture", {})
    plate_number = picture.get("Plate", {}).get("PlateNumber")
    device_id = picture.get("SnapInfo", {}).get("DeviceID")
    return device_id, plate_number


def _handle_camera_webhook(payload, source):
    if not payload:
        logger.warning(f"Received {source} webhook with no valid JSON payload")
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
    try:
        payload = request.get_json(silent=True)
        return _handle_camera_webhook(payload, source="TollgateInfo")
    except Exception as exc:
        logger.error(f"Error handling TollgateInfo: {exc}", exc_info=True)
        return jsonify({"Result": False, "Message": "Internal error"}), 200


@camera_bp.route("/NotificationInfo/KeepAlive", methods=["POST"])
@camera_bp.route("/Notification/KeepAlive", methods=["POST"])
def keep_alive():
    # Contrato oficial: corpo vazio confirma o heartbeat.
    return jsonify({}), 200


@camera_bp.route("/NotificationInfo/DeviceInfo", methods=["POST"])
@camera_bp.route("/Notification/DeviceInfo", methods=["POST"])
def device_info():
    try:
        payload = request.get_json(silent=True) or {}
        device_name = payload.get("DeviceName", "unknown")
        device_id = payload.get("DeviceID", "unknown")
        logger.info(f"Received DeviceInfo: {device_name} (ID: {device_id})")
    except Exception as exc:
        logger.error(f"Error handling DeviceInfo: {exc}", exc_info=True)

    return jsonify({"Result": True, "Message": "Success"}), 200
