"""API REST de consulta ao histórico de leituras.

Único ponto do projeto que expõe os dados salvos para fora — é o que o
dashboard (`templates/index.html`) consome via `fetch()` para montar a
tabela e os cartões de métricas."""

import logging

from flask import Blueprint, jsonify, request

from .. import database
from ..repository import get_filtered_records

logger = logging.getLogger("LPR_WEBHOOK.routes.api")

api_bp = Blueprint("api", __name__)


@api_bp.route("/api/records", methods=["GET"])
def list_records():
    """Lista leituras de placa, mais recentes primeiro, com filtros
    opcionais via query string (`?plate=...&start_date=...&end_date=...`).
    Cada registro do banco é traduzido para um dicionário com chaves em
    inglês (o contrato JSON da API) — isso desacopla o formato exposto do
    nome interno das colunas em `models.py`, então uma renomeação de coluna
    não quebraria automaticamente o frontend."""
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
                    # None quando a leitura não tem imagem salva; o frontend
                    # trata isso mostrando um placeholder "Sem foto".
                    "image_url": f"/static/{record.image_path}" if record.image_path else None,
                    "timestamp": record.timestamp.isoformat(),
                }
                for record in records
            ]
            return jsonify(payload)
        finally:
            # Sessão sempre fechada, mesmo se jsonify()/a serialização acima
            # falhar — evita vazar conexões do pool em caso de erro.
            session.close()

    except Exception as exc:
        logger.error(f"Erro ao buscar registros: {exc}", exc_info=True)
        return jsonify({"error": "Failed to fetch records", "message": str(exc)}), 500
