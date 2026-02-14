"""Modelo ORM das leituras de placa."""

from datetime import datetime

from sqlalchemy import Column, DateTime, Integer, String
from sqlalchemy.orm import declarative_base

Base = declarative_base()


class PlateReading(Base):
    """Uma leitura de placa capturada pela câmera LPR."""

    __tablename__ = "plate_readings"

    id = Column(Integer, primary_key=True, index=True)
    plate = Column(String, index=True, nullable=False)
    plate_color = Column(String, nullable=True)
    vehicle_color = Column(String, nullable=True)
    image_path = Column(String, nullable=True)
    confidence = Column(Integer, nullable=True)
    timestamp = Column(DateTime, default=datetime.utcnow, nullable=False)

    def __repr__(self):
        return f"<PlateReading(id={self.id}, plate={self.plate})>"
