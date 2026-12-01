"""Registro, inicio y cierre de sesión."""
from flask import Blueprint, abort, current_app, jsonify, request, session
from werkzeug.security import check_password_hash, generate_password_hash

from . import correo
from .db import confirmar, consultar, ejecutar
from .seguridad import login_requerido, usuario_actual

bp = Blueprint("auth", __name__, url_prefix="/api/auth")


def hash_password(password: str) -> str:
    return generate_password_hash(password, method="scrypt")


def _datos() -> dict:
    return request.get_json(silent=True) or request.form.to_dict()


@bp.post("/registro")
def registro():
    datos = _datos()
    nombre = str(datos.get("nombre", "")).strip()
    email = str(datos.get("email", "")).strip().lower()
    password = str(datos.get("password", ""))
    rol = datos.get("rol", "")
    fecha_nacimiento = str(datos.get("fecha_nacimiento", ""))
    foto_tarjeta = str(datos.get("foto_tarjeta", "")).strip() or None

    if not nombre or len(nombre) > 120 or not email or "@" not in email or len(email) > 254:
        abort(400, description="Nombre y correo son obligatorios.")
    if len(password) < 10:
        abort(400, description="La contraseña debe tener al menos 10 caracteres.")
    roles = current_app.config["CASO"]["roles"]
    if rol not in roles or not roles[rol].get("registro_publico"):
        abort(400, description="El tipo de cuenta no es válido para registro.")
    try:
        from datetime import date
        nacimiento = date.fromisoformat(fecha_nacimiento)
        if nacimiento >= date.today(): raise ValueError()
    except ValueError:
        abort(400, description="Ingrese una fecha de nacimiento válida.")
    if rol == "profesional" and (not foto_tarjeta or len(foto_tarjeta) > 250000 or not foto_tarjeta.startswith(("data:image/jpeg;base64,", "data:image/png;base64,", "data:image/webp;base64,"))):
        abort(400, description="Adjunte una imagen JPEG, PNG o WebP de máximo 150 KB.")

    if consultar("SELECT id FROM cuentas WHERE email = %s", (email,), uno=True):
        return jsonify(error="El correo ya está registrado."), 409

    estado = "pendiente" if roles.get(rol, {}).get("requiere_aprobacion") else "activo"
    ejecutar(
        "INSERT INTO cuentas (nombre, email, password_hash, rol, estado) VALUES (%s, %s, %s, %s, %s)",
        (nombre, email, hash_password(password), rol, estado),
    )
    confirmar()
    cuenta_id = consultar("SELECT id FROM cuentas WHERE email=%s", (email,), uno=True)["id"]
    ejecutar("INSERT INTO perfiles_salud(cuenta_id,fecha_nacimiento,foto_tarjeta) VALUES(%s,%s,%s)", (cuenta_id, nacimiento, foto_tarjeta))
    referido = str(datos.get("referido", "")).strip()
    if referido.startswith("R") and referido[1:].isdigit():
        ref_id = int(referido[1:])
        if ref_id != cuenta_id and consultar("SELECT id FROM cuentas WHERE id=%s AND estado='activo' AND rol IN ('paciente','profesional')", (ref_id,), uno=True):
            ejecutar("UPDATE perfiles_salud SET referido_por=%s WHERE cuenta_id=%s", (ref_id, cuenta_id))
            ejecutar("UPDATE perfiles_salud SET puntos=puntos+10 WHERE cuenta_id=%s", (ref_id,))
    confirmar()

    texto = (
        "Su cuenta fue creada y quedó pendiente de aprobación."
        if estado == "pendiente"
        else "Su cuenta fue creada y ya puede iniciar sesión."
    )
    correo.enviar(email, "Registro recibido", f"Hola {nombre}. {texto}")
    return jsonify(mensaje=texto), 201


@bp.post("/ingresar")
def ingresar():
    datos = _datos()
    email = str(datos.get("email", "")).strip().lower()
    password = str(datos.get("password", ""))

    cuenta = consultar("SELECT * FROM cuentas WHERE email = %s", (email,), uno=True)
    if not cuenta or not check_password_hash(cuenta["password_hash"], password):
        return jsonify(error="Correo o contraseña incorrectos."), 401
    if cuenta["estado"] != "activo":
        return jsonify(error=f"La cuenta está en estado '{cuenta['estado']}'."), 403

    session.clear()
    session.permanent = True
    session["id_cuenta"] = cuenta["id"]
    session["nombre"] = cuenta["nombre"]
    session["email"] = cuenta["email"]
    session["rol"] = cuenta["rol"]
    return jsonify(usuario={"id": cuenta["id"], "nombre": cuenta["nombre"], "email": cuenta["email"], "rol": cuenta["rol"]})


@bp.post("/salir")
def salir():
    session.clear()
    return jsonify(mensaje="Sesión cerrada.")


@bp.get("/yo")
@login_requerido
def yo():
    return jsonify(usuario=usuario_actual())
