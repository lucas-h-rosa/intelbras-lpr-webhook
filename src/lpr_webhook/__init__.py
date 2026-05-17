"""Pacote principal do serviço de webhook LPR.

Reexporta `create_app` (e o módulo `database`) para que `main.py`, na raiz
do projeto, possa fazer `from lpr_webhook import create_app, database` sem
precisar conhecer a estrutura interna do pacote (`app.py`, `database.py`
etc.) — esse é o único ponto de entrada público do pacote."""

from . import database
from .app import create_app

__all__ = ["create_app", "database"]
