"""Rutas de soporte y ejemplos: salud, configuración, directorio, perfil y API externa."""
from flask import Blueprint, abort, current_app, jsonify, request, session

from . import api_externa
from .db import confirmar, consultar, ejecutar
from .seguridad import login_requerido

bp = Blueprint("general", __name__, url_prefix="/api")


@bp.get("/salud")
def salud():
    consultar("SELECT 1 AS ok", uno=True)
    return jsonify(estado="ok")


@bp.get("/config")
def config_publica():
    caso = current_app.config["CASO"]
    return jsonify(
        caso=caso["clave"],
        nombre=caso["nombre"],
        roles=caso["roles"],
        api_externa=current_app.config["EXTERNAL_API_BASE_URL"],
    )


# ----------------------------------------------------------------- Directorio
@bp.get("/directorio")
def directorio():
    """Busca cuentas activas por nombre. Ejemplo para el directorio o catálogo del caso."""
    termino = request.args.get("q", "")
    if current_app.config["CASO"]["clave"] == "healthsync":
        resultados = consultar("SELECT id,nombre,rol FROM cuentas WHERE estado='activo' AND rol='profesional' AND nombre LIKE %s ORDER BY nombre", (f"%{termino[:100]}%",))
    else:
        resultados = consultar("SELECT id,nombre,rol FROM cuentas WHERE estado='activo' AND nombre LIKE %s ORDER BY nombre", (f"%{termino[:100]}%",))
    return jsonify(resultados=resultados)


# --------------------------------------------------------------------- Perfil
@bp.get("/cuentas/<int:id_cuenta>")
@login_requerido
def ver_cuenta(id_cuenta):
    if id_cuenta != session.get("id_cuenta") and session.get("rol") != "admin":
        abort(403)
    cuenta = consultar("SELECT id, nombre, email, rol, estado, creado_en FROM cuentas WHERE id = %s", (id_cuenta,), uno=True)
    if not cuenta:
        abort(404)
    return jsonify(cuenta=cuenta)


@bp.put("/cuentas/<int:id_cuenta>")
@login_requerido
def actualizar_cuenta(id_cuenta):
    if id_cuenta != session.get("id_cuenta") and session.get("rol") != "admin":
        abort(403)
    datos = request.get_json(silent=True) or {}
    if not datos or set(datos) - {"nombre"}:
        abort(400, description="No hay datos para actualizar.")
    nombre = str(datos.get("nombre", "")).strip()
    if not nombre or len(nombre) > 120:
        abort(400, description="El nombre debe tener entre 1 y 120 caracteres.")
    ejecutar("UPDATE cuentas SET nombre = %s WHERE id = %s", (nombre, id_cuenta))
    confirmar()
    if id_cuenta == session.get("id_cuenta") and "nombre" in datos:
        session["nombre"] = datos["nombre"]
    cuenta = consultar("SELECT id, nombre, email, rol, estado FROM cuentas WHERE id = %s", (id_cuenta,), uno=True)
    return jsonify(cuenta=cuenta)


# ---------------------------------------------------------------- API externa
@bp.get("/ejemplo/api-externa")
@login_requerido
def ejemplo_api_externa():
    """Consulta la API configurada del caso; no acepta destinos arbitrarios."""
    caso = current_app.config["CASO"]["clave"]
    try:
        if caso == "healthsync":
            respuesta = api_externa.get(
                api_externa.url("dataPoints"),
                params={"schema": "heart-rate", "usuario": session["id_cuenta"], "dias": 1},
            )
            return jsonify(fuente="Open mHealth (simulada)", muestras=respuesta.json()[:5])
        respuesta = api_externa.get(api_externa.url("models"))
        return jsonify(fuente="OpenRouter (simulada)", modelos=respuesta.json())
    except api_externa.ErrorApiExterna as error:
        return jsonify(error=f"La API externa no respondió: {error}"), 502
