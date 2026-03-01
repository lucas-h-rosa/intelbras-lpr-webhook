"""Application factory: monta a instância Flask com CORS, rotas e tratamento de erros."""

from flask import Flask, jsonify, request
from flask_cors import CORS

from .routes.api import api_bp
from .routes.camera import camera_bp
from .routes.web import web_bp


def create_app(config):
    app = Flask(__name__)
    # Config fica acessível às blueprints via current_app.config["APP_CONFIG"].
    app.config["APP_CONFIG"] = config

    CORS(app, resources={r"/api/*": {"origins": "*"}, r"/*": {"origins": "*"}})

    @app.after_request
    def add_cors_headers(response):
        response.headers.add("Access-Control-Allow-Headers", "Content-Type,Authorization")
        response.headers.add("Access-Control-Allow-Methods", "GET,PUT,POST,DELETE,OPTIONS")
        return response

    app.register_blueprint(camera_bp)
    app.register_blueprint(api_bp)
    app.register_blueprint(web_bp)

    @app.errorhandler(404)
    def not_found(_error):
        if request.path.startswith("/api/"):
            return jsonify({"erro": "Rota não encontrada"}), 404
        return "<h1>404 - Página não encontrada</h1>", 404

    return app
