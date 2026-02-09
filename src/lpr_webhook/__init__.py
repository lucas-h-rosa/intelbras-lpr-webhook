# Pacote principal do serviço de webhook LPR.
# Reexporta create_app para permitir "from lpr_webhook import create_app".
from .app import create_app

__all__ = ["create_app"]
