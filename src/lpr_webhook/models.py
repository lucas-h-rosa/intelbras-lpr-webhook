"""Modelo ORM das leituras de placa.

Único model do projeto — deliberadamente simples porque o domínio também é
simples (uma leitura = uma linha). `Base` é a classe declarativa que
`database.create_tables()` usa para saber quais tabelas criar."""

from datetime import datetime

from sqlalchemy import Column, DateTime, Integer, String
from sqlalchemy.orm import declarative_base

Base = declarative_base()


class PlateReading(Base):
    """Uma leitura de placa capturada pela câmera LPR, já processada e
    persistida por `services/plate_capture.py`. O nome da tabela
    (`plate_readings`) é em inglês para seguir a convenção de identificadores
    do projeto, mesmo os dados dentro dela vindo originalmente do payload da
    câmera (que usa seus próprios nomes de campo, ex.: `PlateNumber`)."""

    __tablename__ = "plate_readings"

    id = Column(Integer, primary_key=True, index=True)
    # Indexado porque toda consulta relevante filtra por placa
    # (repository.get_filtered_records) — sem índice, isso seria table scan.
    plate = Column(String, index=True, nullable=False)
    plate_color = Column(String, nullable=True)
    vehicle_color = Column(String, nullable=True)
    # Caminho relativo dentro de static/ (ex.: "captures/123-ABC1234-...jpg"),
    # não o caminho absoluto do disco — nulo quando a câmera não mandou
    # imagem ou ela falhou na decodificação (ver plate_capture.py).
    image_path = Column(String, nullable=True)
    # Confiabilidade da leitura no range 0-255 definido pela documentação da
    # câmera (não é uma porcentagem 0-100).
    confidence = Column(Integer, nullable=True)
    # Vem do campo SnapInfo.AccurateTime do payload quando presente; cai para
    # o horário do servidor no momento do recebimento quando ausente/inválido
    # (ver plate_capture.py). Não é o timestamp de inserção no banco.
    timestamp = Column(DateTime, default=datetime.utcnow, nullable=False)

    def __repr__(self):
        return f"<PlateReading(id={self.id}, plate={self.plate})>"
