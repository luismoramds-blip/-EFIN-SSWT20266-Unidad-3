"""Fábrica de la aplicación Flask."""
import logging

from flask import Flask, current_app, jsonify, request
from werkzeug.exceptions import HTTPException

from . import db, rutas_auth, rutas_generales, rutas_internas, rutas_healthsync
from .config import cargar_configuracion


def create_app() -> Flask:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")

    app = Flask(__name__)
    app.config.update(cargar_configuracion())

    app.register_blueprint(rutas_generales.bp)
    app.register_blueprint(rutas_auth.bp)
    app.register_blueprint(rutas_internas.bp)
    app.register_blueprint(rutas_healthsync.bp)
    app.teardown_appcontext(db.cerrar)

    @app.after_request
    def cors(respuesta):
        respuesta.headers["X-Content-Type-Options"] = "nosniff"
        respuesta.headers["X-Frame-Options"] = "DENY"
        respuesta.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
        # Permite consumir la API desde el servidor de desarrollo de Vite u otros clientes.
        origen = request.headers.get("Origin")
        if origen and origen in current_app.config.get("CORS_ORIGINS", []):
            respuesta.headers["Access-Control-Allow-Origin"] = origen
            respuesta.headers.add("Vary", "Origin")
            respuesta.headers["Access-Control-Allow-Credentials"] = "true"
            respuesta.headers["Access-Control-Allow-Headers"] = "Content-Type"
            respuesta.headers["Access-Control-Allow-Methods"] = "GET, POST, PUT, DELETE, OPTIONS"
        return respuesta

    @app.errorhandler(HTTPException)
    def error_http(error):
        return jsonify(error=error.description or error.name), error.code

    @app.errorhandler(Exception)
    def error_inesperado(error):
        app.logger.exception("Error no controlado")
        return jsonify(error="Ocurrió un error interno."), 500

    return app
