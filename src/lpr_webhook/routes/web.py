"""Dashboard web e assets estáticos servidos ao operador."""

import logging
import os

from flask import Blueprint, current_app, render_template, request, send_file

from ..network import get_client_ip, is_ip_allowed

logger = logging.getLogger("LPR_WEBHOOK.routes.web")

web_bp = Blueprint("web", __name__)


def _frontend_access_allowed():
    config = current_app.config["APP_CONFIG"]
    client_ip = get_client_ip(request)
    if is_ip_allowed(client_ip, config.frontend_allowed_ips):
        return True
    logger.warning(f"Acesso negado ao frontend para IP {client_ip or 'desconhecido'}")
    return False


@web_bp.route("/", methods=["GET"])
def index():
    if not _frontend_access_allowed():
        return "Acesso negado.", 403
    return render_template("index.html")


@web_bp.route("/favicon.ico", methods=["GET"])
def favicon():
    icon_path = os.path.join(current_app.static_folder, "camera.png")
    if not os.path.exists(icon_path):
        return "", 204
    return send_file(icon_path, mimetype="image/png")
