"""Endpoints internos para el robot C++ (servicio "worker").

Cada petición debe traer el encabezado X-Internal-Token con el valor de WORKER_TOKEN.
Agregue aquí los endpoints que necesiten sus robots.
"""
from flask import Blueprint, Response, abort, current_app, request

from . import correo
from .db import confirmar, consultar, ejecutar

bp = Blueprint("interno", __name__, url_prefix="/api/internal")


@bp.before_request
def verificar_token():
    if request.headers.get("X-Internal-Token") != current_app.config["WORKER_TOKEN"]:
        abort(401)


@bp.get("/pendientes")
def pendientes():
    """Cuentas pendientes de aprobación, una por línea: id|nombre|email."""
    cuentas = consultar("SELECT id, nombre, email FROM cuentas WHERE estado = 'pendiente' ORDER BY id")
    lineas = [f"{c['id']}|{c['nombre']}|{c['email']}" for c in cuentas]
    return Response("\n".join(lineas) + ("\n" if lineas else ""), mimetype="text/plain")


@bp.post("/profesionales/<int:cuenta_id>/validar")
def validar_profesional(cuenta_id):
    """Robot: simula la revisión automática de que la solicitud incluye documento."""
    cuenta = consultar("SELECT c.id,c.nombre,c.email,p.foto_tarjeta FROM cuentas c JOIN perfiles_salud p ON p.cuenta_id=c.id WHERE c.id=%s AND c.rol='profesional' AND c.estado='pendiente'", (cuenta_id,), uno=True)
    if not cuenta or not cuenta["foto_tarjeta"] or not cuenta["foto_tarjeta"].startswith(("data:image/jpeg;base64,", "data:image/png;base64,", "data:image/webp;base64,")):
        return Response("incompleta\n", status=422, mimetype="text/plain")
    ejecutar("UPDATE cuentas SET estado='activo' WHERE id=%s AND estado='pendiente'", (cuenta_id,))
    confirmar()
    correo.enviar(cuenta["email"], "Cuenta HealthSync activada", "La validación automática de su documentación fue completada.")
    return Response("aprobada\n", mimetype="text/plain")
