"""Consultas de leitura sobre as leituras de placa."""

from datetime import datetime, timedelta
from typing import Optional

from sqlalchemy import func

from .models import PlateReading


def get_filtered_records(
    session,
    plate: Optional[str] = None,
    start_date: Optional[str] = None,
    end_date: Optional[str] = None,
):
    query = session.query(PlateReading)

    if plate and plate.strip():
        # Remove hífen/espaço e ignora caixa para casar variações de formatação da placa.
        normalized_plate = plate.replace("-", "").replace(" ", "").upper().strip()
        if normalized_plate:
            query = query.filter(
                func.replace(func.upper(PlateReading.plate), "-", "").like(f"%{normalized_plate}%")
            )

    has_date_filter = (start_date and start_date.strip()) or (end_date and end_date.strip())

    if has_date_filter:
        if start_date and start_date.strip():
            try:
                start_dt = datetime.strptime(start_date.strip(), "%Y-%m-%d")
                query = query.filter(PlateReading.timestamp >= start_dt)
            except ValueError:
                pass

        if end_date and end_date.strip():
            try:
                end_dt = datetime.strptime(end_date.strip(), "%Y-%m-%d") + timedelta(days=1)
                query = query.filter(PlateReading.timestamp < end_dt)
            except ValueError:
                pass

    return query.order_by(PlateReading.timestamp.desc()).all()
