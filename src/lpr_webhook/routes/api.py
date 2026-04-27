"""API REST de consulta ao histórico de leituras."""

import logging

from flask import Blueprint, jsonify, request

from .. import database
from ..repository import get_filtered_records

logger = logging.getLogger("LPR_WEBHOOK.routes.api")

api_bp = Blueprint("api", __name__)


@api_bp.route("/api/records", methods=["GET"])
def list_records():
    try:
        plate = request.args.get("plate")
        start_date = request.args.get("start_date")
        end_date = request.args.get("end_date")

        session = database.new_session()
        try:
            records = get_filtered_records(session, plate, start_date, end_date)
            payload = [
                {
                    "id": record.id,
                    "plate": record.plate,
                    "plate_color": record.plate_color,
                    "vehicle_color": record.vehicle_color,
                    "confidence": record.confidence,
                    "image_url": f"/static/{record.image_path}" if record.image_path else None,
                    "timestamp": record.timestamp.isoformat(),
                }
                for record in records
            ]
            return jsonify(payload)
        finally:
            session.close()

    except Exception as exc:
        logger.error(f"Error fetching records: {exc}", exc_info=True)
        return jsonify({"error": "Failed to fetch records", "message": str(exc)}), 500
