"""Consultas de leitura sobre as leituras de placa.

Separado de `database.py` (que cuida só de engine/conexão) e de
`services/plate_capture.py` (que cuida da escrita) para manter a leitura do
histórico — usada por `routes/api.py` — isolada da lógica de ingestão da
câmera, mesmo as duas mexendo na mesma tabela."""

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
    """Retorna as leituras mais recentes primeiro, filtradas opcionalmente
    por placa (substring, ignorando caixa e hífen) e por intervalo de datas
    (inclusive nos dois extremos). Qualquer filtro omitido/vazio é ignorado
    — chamar sem argumentos retorna todo o histórico."""
    query = session.query(PlateReading)

    if plate and plate.strip():
        # Remove hífen/espaço e ignora caixa para casar variações de
        # formatação (usuário pode digitar "abc-1234", a câmera salva
        # "ABC1234"): normalizamos os dois lados da comparação da mesma forma.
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
                # Data em formato inesperado: ignora o filtro em vez de
                # quebrar a consulta inteira por um parâmetro malformado.
                pass

        if end_date and end_date.strip():
            try:
                # +1 dia e "<" (em vez de "<=" no fim do dia) inclui o dia
                # inteiro de end_date sem precisar lidar com hora/minuto/segundo
                # — datetime.strptime("2026-08-02") vira meia-noite, então um
                # registro às 23h desse dia ficaria de fora sem esse ajuste.
                end_dt = datetime.strptime(end_date.strip(), "%Y-%m-%d") + timedelta(days=1)
                query = query.filter(PlateReading.timestamp < end_dt)
            except ValueError:
                pass

    return query.order_by(PlateReading.timestamp.desc()).all()
