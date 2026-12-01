"""Carga de configuración desde variables de entorno."""
import json
import os
from datetime import timedelta
from pathlib import Path

RAIZ_CASOS = Path(__file__).resolve().parents[2] / "casos"


def cargar_caso() -> dict:
    """Lee casos/<caso>/caso.json: roles, cuentas de prueba y API externa."""
    caso = os.environ.get("CASO", "healthsync").lower()
    with open(RAIZ_CASOS / caso / "caso.json", encoding="utf-8") as archivo:
        datos = json.load(archivo)
    datos["clave"] = caso
    return datos


def parametros_db() -> dict:
    return {
        "host": os.environ.get("DB_HOST", "db"),
        "port": int(os.environ.get("DB_PORT", "3306")),
        "user": os.environ.get("DB_USER", os.environ.get("MYSQL_USER", "app")),
        "password": os.environ.get("DB_PASSWORD", os.environ.get("MYSQL_PASSWORD", "")),
        "database": os.environ.get("MYSQL_DATABASE", "app"),
        "connection_timeout": 5,
    }


def cargar_configuracion() -> dict:
    caso = cargar_caso()
    secret_key = os.environ.get("SECRET_KEY", "")
    worker_token = os.environ.get("WORKER_TOKEN", "")
    if len(secret_key) < 32 or len(worker_token) < 32:
        raise RuntimeError("Configure SECRET_KEY y WORKER_TOKEN con al menos 32 caracteres en .env.")
    url_externa = os.environ.get("EXTERNAL_API_BASE_URL", "").strip() or caso["api_externa"]["url_simulador"]
    return {
        "SECRET_KEY": secret_key,
        "SESSION_COOKIE_NAME": "sesion",
        # La autenticación viaja en una cookie accesible solo por el servidor.
        "SESSION_COOKIE_HTTPONLY": True,
        "SESSION_COOKIE_SAMESITE": "Lax",
        "SESSION_COOKIE_SECURE": os.environ.get("COOKIE_SECURE", "false").lower() == "true",
        "CORS_ORIGINS": [o.strip() for o in os.environ.get("CORS_ORIGINS", "http://127.0.0.1:5173,http://localhost:5173").split(",") if o.strip()],
        "PERMANENT_SESSION_LIFETIME": timedelta(days=30),
        "CASO": caso,
        "DB": parametros_db(),
        "WORKER_TOKEN": worker_token,
        "SMTP_HOST": os.environ.get("SMTP_HOST", "mailpit"),
        "SMTP_PORT": int(os.environ.get("SMTP_PORT", "1025")),
        "MAIL_FROM": os.environ.get("MAIL_FROM", f"no-responder@{caso['clave']}.test"),
        "EXTERNAL_API_BASE_URL": url_externa.rstrip("/"),
        "EXTERNAL_API_KEY": os.environ.get("EXTERNAL_API_KEY", ""),
    }
