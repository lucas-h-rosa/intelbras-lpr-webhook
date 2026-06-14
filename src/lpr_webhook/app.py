"""Application factory do Flask.

Em vez de criar o `Flask(__name__)` direto num módulo global, expomos uma
função `create_app()` que recebe a config já carregada e monta a aplicação do
zero a cada chamada. Isso evita estado global compartilhado entre módulos
(problema clássico de apps Flask "simples") e permite criar múltiplas
instâncias isoladas em testes, cada uma com sua própria config."""

from flask import Flask, jsonify, request
from flask_cors import CORS

from .routes.api import api_bp
from .routes.camera import camera_bp
from .routes.web import web_bp


def create_app(config):
    """Monta e retorna a aplicação Flask: registra CORS, as três blueprints
    (câmera, API, web) e o handler de 404. `config` é um `AppConfig` já
    validado por `config.load_config()` — esta função não lê variáveis de
    ambiente diretamente, só recebe o que já foi resolvido."""
    app = Flask(__name__)
    # Guardamos a config no app.config em vez de em uma variável global do
    # módulo: cada blueprint acessa via `current_app.config["APP_CONFIG"]`,
    # o que mantém tudo isolado por instância (relevante para testes).
    app.config["APP_CONFIG"] = config

    # CORS liberado para qualquer origem: o dashboard e a API são consumidos
    # tanto pelo próprio Flask (mesma origem) quanto por quem abrir o painel
    # localmente via file:// durante desenvolvimento — não há autenticação
    # por sessão/cookie que um CORS restritivo precisasse proteger aqui.
    CORS(app, resources={r"/api/*": {"origins": "*"}, r"/*": {"origins": "*"}})

    @app.after_request
    def add_cors_headers(response):
        # flask-cors já cobre a maioria dos casos, mas alguns clientes HTTP
        # (a própria câmera, por exemplo) fazem preflight OPTIONS sem
        # Origin; garantimos os headers manualmente para não depender disso.
        response.headers.add("Access-Control-Allow-Headers", "Content-Type,Authorization")
        response.headers.add("Access-Control-Allow-Methods", "GET,PUT,POST,DELETE,OPTIONS")
        return response

    app.register_blueprint(camera_bp)
    app.register_blueprint(api_bp)
    app.register_blueprint(web_bp)

    @app.errorhandler(404)
    def not_found(_error):
        # Rotas de API devem sempre responder JSON (é o que o frontend e
        # scripts de integração esperam); qualquer outra rota é navegação
        # de humano no navegador, então devolve HTML.
        if request.path.startswith("/api/"):
            return jsonify({"error": "Route not found"}), 404
        return "<h1>404 - Página não encontrada</h1>", 404

    return app
