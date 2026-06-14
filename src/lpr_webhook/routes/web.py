"""Dashboard web e favicon servidos ao operador.

As imagens de captura (`/static/captures/...`) e o favicon
(`/static/camera.png`) não passam por este blueprint — são servidos
diretamente pela rota estática padrão do Flask, criada automaticamente a
partir de `static_folder` (ver `app.py`). Aqui só ficam as rotas que exigem
alguma lógica: checagem de IP e o fallback de `/favicon.ico`."""

import logging
import os

from flask import Blueprint, current_app, render_template, request, send_file

from ..network import get_client_ip, is_ip_allowed

logger = logging.getLogger("LPR_WEBHOOK.routes.web")

web_bp = Blueprint("web", __name__)


def _frontend_access_allowed():
    """Confere se o IP de quem está pedindo o dashboard está na allowlist
    configurada em `FRONTEND_ALLOWED_IPS`. Lista vazia (padrão) libera
    qualquer IP — ver `network.is_ip_allowed`."""
    config = current_app.config["APP_CONFIG"]
    client_ip = get_client_ip(request)
    if is_ip_allowed(client_ip, config.frontend_allowed_ips):
        return True
    logger.warning(f"Acesso negado ao dashboard para IP {client_ip or 'desconhecido'}")
    return False


@web_bp.route("/", methods=["GET"])
def index():
    """Serve o dashboard (`templates/index.html`) via Jinja. O template não
    usa nenhuma variável do Jinja de fato — é renderizado só para reaproveitar
    o mecanismo padrão do Flask de resolver o caminho do arquivo, em vez de
    abrir/ler o HTML manualmente."""
    if not _frontend_access_allowed():
        return "Acesso negado.", 403
    return render_template("index.html")


@web_bp.route("/favicon.ico", methods=["GET"])
def favicon():
    """Alguns navegadores pedem `/favicon.ico` direto na raiz, ignorando o
    `<link rel="icon">` declarado no HTML — esta rota cobre esse caso
    redirecionando para o mesmo `camera.png` usado como ícone da página,
    evitando um 404 "silencioso" nos logs de acesso."""
    icon_path = os.path.join(current_app.static_folder, "camera.png")
    if not os.path.exists(icon_path):
        return "", 204
    return send_file(icon_path, mimetype="image/png")
