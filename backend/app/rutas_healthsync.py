"""Flujos de salud: validación, wearables, citas, alertas y créditos."""
from datetime import datetime

from flask import Blueprint, Response, abort, jsonify, request, session

from . import api_externa, correo
from .db import confirmar, consultar, ejecutar
from .seguridad import login_requerido, rol_requerido

bp = Blueprint("healthsync", __name__, url_prefix="/api/healthsync")
MEDIDAS = {"heart-rate": ("heart_rate", "beats/min"), "step-count": ("step_count", "steps"),
           "oxygen-saturation": ("oxygen_saturation", "%"), "sleep-duration": ("sleep_duration", "h")}


@bp.get("/admin/profesionales")
@login_requerido
@rol_requerido("admin")
def profesionales_pendientes():
    return jsonify(resultados=consultar("SELECT c.id,c.nombre,c.email,c.creado_en,p.foto_tarjeta FROM cuentas c JOIN perfiles_salud p ON p.cuenta_id=c.id WHERE c.rol='profesional' AND c.estado='pendiente' ORDER BY c.id"))


@bp.post("/admin/profesionales/<int:cuenta_id>/<accion>")
@login_requerido
@rol_requerido("admin")
def validar_profesional(cuenta_id, accion):
    if accion not in ("aprobar", "rechazar"): abort(400)
    cuenta = consultar("SELECT id,nombre,email FROM cuentas WHERE id=%s AND rol='profesional' AND estado='pendiente'", (cuenta_id,), uno=True)
    if not cuenta: abort(404)
    estado = "activo" if accion == "aprobar" else "rechazado"
    ejecutar("UPDATE cuentas SET estado=%s WHERE id=%s", (estado, cuenta_id)); confirmar()
    if estado == "activo": correo.enviar(cuenta["email"], "Cuenta HealthSync activada", "Su cuenta profesional fue aprobada.")
    return jsonify(estado=estado)


@bp.post("/wearables/sincronizar")
@login_requerido
@rol_requerido("paciente")
def sincronizar():
    paciente = session["id_cuenta"]
    proveedor = str((request.get_json(silent=True) or {}).get("proveedor", "simulado"))[:80]
    ejecutar("INSERT IGNORE INTO dispositivos(paciente_id,proveedor) VALUES(%s,%s)", (paciente, proveedor))
    nuevos = 0
    try:
        for esquema, (campo, unidad) in MEDIDAS.items():
            resp = api_externa.get(api_externa.url("dataPoints"), {"schema": esquema, "usuario": paciente, "dias": 1})
            if not resp.ok: abort(502, description="El proveedor de datos rechazó la sincronización.")
            for punto in resp.json():
                cuerpo = punto.get("body", {})
                dato = cuerpo.get(campo, {})
                valor = dato.get("value")
                fecha = cuerpo.get("effective_time_frame", {}).get("date_time") or punto["header"]["creation_date_time"]
                if isinstance(valor, (int, float)):
                    ejecutar("INSERT IGNORE INTO metricas(paciente_id,metrica,valor,unidad,tomada_en) VALUES(%s,%s,%s,%s,%s)", (paciente, esquema, valor, unidad, datetime.fromisoformat(fecha.replace("Z", "+00:00")).replace(tzinfo=None)))
                    nuevos += 1
    except (api_externa.ErrorApiExterna, ValueError, KeyError, TypeError):
        abort(502, description="No fue posible sincronizar los datos del dispositivo.")
    confirmar()
    return jsonify(importadas=nuevos), 201


@bp.get("/metricas")
@login_requerido
def metricas():
    quien = session["id_cuenta"]
    paciente = request.args.get("paciente", type=int) or quien
    if paciente != quien:
        autorizado = session.get("rol") == "admin" or (session.get("rol") == "profesional" and consultar("SELECT id FROM citas WHERE paciente_id=%s AND profesional_id=%s AND consentimiento=1 AND estado IN ('confirmada','realizada')", (paciente, quien), uno=True))
        if not autorizado: abort(403)
    return jsonify(metricas=consultar("SELECT id,metrica,valor,unidad,tomada_en FROM metricas WHERE paciente_id=%s ORDER BY tomada_en DESC LIMIT 500", (paciente,)))


@bp.get("/dispositivos")
@login_requerido
@rol_requerido("paciente")
def dispositivos():
    return jsonify(dispositivos=consultar("SELECT id,proveedor,vinculado_en FROM dispositivos WHERE paciente_id=%s", (session["id_cuenta"],)))


@bp.get("/creditos")
@login_requerido
def creditos():
    cuenta = consultar("SELECT creditos,puntos,premium_hasta FROM perfiles_salud WHERE cuenta_id=%s", (session["id_cuenta"],), uno=True)
    return jsonify(cuenta or {"creditos": 0, "puntos": 0})


@bp.post("/referidos/canjear")
@login_requerido
def canjear_puntos():
    from .db import conexion
    conn=conexion(); cur=conn.cursor()
    try:
        cur.execute("SELECT puntos,premium_hasta FROM perfiles_salud WHERE cuenta_id=%s FOR UPDATE", (session["id_cuenta"],)); row=cur.fetchone()
        if not row or row[0] < 100:
            conn.rollback(); abort(400, description="Se requieren 100 puntos para canjear un mes premium.")
        cur.execute("UPDATE perfiles_salud SET puntos=puntos-100,premium_hasta=DATE_ADD(GREATEST(COALESCE(premium_hasta,CURDATE()),CURDATE()),INTERVAL 1 MONTH) WHERE cuenta_id=%s", (session["id_cuenta"],))
        conn.commit(); cur.close()
    except Exception: conn.rollback(); raise
    return jsonify(mensaje="Un mes premium fue agregado.")


@bp.post("/transferencias")
@login_requerido
def transferir():
    datos = request.get_json(silent=True) or {}; destino = datos.get("destino"); cantidad = datos.get("creditos")
    if not isinstance(destino, int) or not isinstance(cantidad, int) or cantidad < 1 or destino == session["id_cuenta"]: abort(400)
    origen = session["id_cuenta"]
    from .db import conexion
    conn = conexion()
    try:
        cur = conn.cursor()
        cur.execute("SELECT creditos FROM perfiles_salud WHERE cuenta_id=%s FOR UPDATE", (origen,)); saldo = cur.fetchone()
        cur.execute("SELECT cuenta_id FROM perfiles_salud WHERE cuenta_id=%s FOR UPDATE", (destino,)); existe = cur.fetchone()
        if not saldo or not existe or saldo[0] < cantidad: conn.rollback(); abort(400, description="Saldo insuficiente o cuenta destino inválida.")
        cur.execute("UPDATE perfiles_salud SET creditos=creditos-%s WHERE cuenta_id=%s", (cantidad, origen))
        cur.execute("UPDATE perfiles_salud SET creditos=creditos+%s WHERE cuenta_id=%s", (cantidad, destino))
        cur.execute("INSERT INTO transferencias(origen_id,destino_id,creditos) VALUES(%s,%s,%s)", (origen,destino,cantidad))
        conn.commit(); cur.close()
    except Exception:
        conn.rollback(); raise
    return jsonify(mensaje="Transferencia realizada."), 201


@bp.post("/citas")
@login_requerido
@rol_requerido("paciente")
def agendar():
    datos = request.get_json(silent=True) or {}
    try: profesional = int(datos.get("profesional_id")); fecha = datetime.fromisoformat(datos.get("fecha", "")); consentimiento = bool(datos.get("consentimiento", False))
    except (TypeError, ValueError): abort(400, description="Profesional y fecha válidos son obligatorios.")
    if fecha <= datetime.now(): abort(400, description="La cita debe ser futura.")
    from .db import conexion
    conn=conexion(); cur=conn.cursor()
    try:
        cur.execute("SELECT id FROM cuentas WHERE id=%s AND rol='profesional' AND estado='activo'", (profesional,))
        if not cur.fetchone(): conn.rollback(); abort(400, description="Profesional no disponible.")
        cur.execute("SELECT creditos FROM perfiles_salud WHERE cuenta_id=%s FOR UPDATE", (session["id_cuenta"],)); row=cur.fetchone()
        if not row or row[0] < 10: conn.rollback(); abort(400, description="No hay créditos suficientes.")
        cur.execute("UPDATE perfiles_salud SET creditos=creditos-10 WHERE cuenta_id=%s", (session["id_cuenta"],))
        cur.execute("INSERT INTO citas(paciente_id,profesional_id,fecha,costo,consentimiento) VALUES(%s,%s,%s,10,%s)", (session["id_cuenta"],profesional,fecha,consentimiento))
        cid=cur.lastrowid; conn.commit(); cur.close()
    except Exception: conn.rollback(); raise
    return jsonify(id=cid, estado="confirmada", costo=10), 201


@bp.get("/citas")
@login_requerido
def citas():
    uid=session["id_cuenta"]
    return jsonify(citas=consultar("SELECT c.id,c.paciente_id,c.profesional_id,p.nombre paciente,pr.nombre profesional,c.fecha,c.costo,c.estado,c.consentimiento,c.diagnostico,c.notas FROM citas c JOIN cuentas p ON p.id=c.paciente_id JOIN cuentas pr ON pr.id=c.profesional_id WHERE c.paciente_id=%s OR c.profesional_id=%s ORDER BY c.fecha DESC", (uid,uid)))


@bp.put("/citas/<int:cita_id>/notas")
@login_requerido
@rol_requerido("profesional")
def notas(cita_id):
    datos=request.get_json(silent=True) or {}; diagnostico=str(datos.get("diagnostico", "")).strip(); nota=str(datos.get("notas", "")).strip()
    if len(diagnostico)>500 or len(nota)>10000 or not diagnostico: abort(400)
    if not consultar("SELECT id FROM citas WHERE id=%s AND profesional_id=%s", (cita_id,session["id_cuenta"]), uno=True): abort(404)
    ejecutar("UPDATE citas SET diagnostico=%s,notas=%s,estado='realizada' WHERE id=%s", (diagnostico,nota,cita_id)); confirmar()
    return jsonify(mensaje="Notas clínicas guardadas.")


@bp.route("/alertas", methods=["GET", "POST"])
@login_requerido
@rol_requerido("paciente")
def alertas():
    uid=session["id_cuenta"]
    if request.method == "GET": return jsonify(alertas=consultar("SELECT id,metrica,operador,umbral,profesional_id,activa,ultimo_disparo FROM alertas WHERE paciente_id=%s", (uid,)))
    d=request.get_json(silent=True) or {}; metrica=d.get("metrica"); op=d.get("operador"); profesional=d.get("profesional_id") or None
    try: umbral=float(d.get("umbral"))
    except (TypeError,ValueError): abort(400)
    if metrica not in MEDIDAS or op not in ("gt","lt") or not 0 <= umbral <= 100000: abort(400)
    if profesional and not consultar("SELECT id FROM cuentas WHERE id=%s AND rol='profesional' AND estado='activo'", (profesional,), uno=True): abort(400)
    aid=ejecutar("INSERT INTO alertas(paciente_id,metrica,operador,umbral,profesional_id) VALUES(%s,%s,%s,%s,%s)", (uid,metrica,op,umbral,profesional)); confirmar()
    return jsonify(id=aid), 201


@bp.delete("/alertas/<int:alerta_id>")
@login_requerido
@rol_requerido("paciente")
def eliminar_alerta(alerta_id):
    ejecutar("DELETE FROM alertas WHERE id=%s AND paciente_id=%s", (alerta_id,session["id_cuenta"])); confirmar(); return jsonify(mensaje="Alerta eliminada.")


@bp.get("/internal/alertas")
def alertas_robot():
    # Protegido adicionalmente por el token que valida rutas_internas.
    from flask import abort as flask_abort, current_app
    if request.headers.get("X-Internal-Token") != current_app.config["WORKER_TOKEN"]: flask_abort(401)
    filas=consultar("SELECT a.id FROM alertas a JOIN metricas m ON m.id=(SELECT MAX(m2.id) FROM metricas m2 WHERE m2.paciente_id=a.paciente_id AND m2.metrica=a.metrica) WHERE a.activa=1 AND (a.ultimo_disparo IS NULL OR a.ultimo_disparo < DATE_SUB(NOW(), INTERVAL 1 HOUR)) AND ((a.operador='gt' AND m.valor>a.umbral) OR (a.operador='lt' AND m.valor<a.umbral))")
    return Response("".join(f"{f['id']}\n" for f in filas), mimetype="text/plain")


@bp.post("/internal/alertas/<int:alerta_id>/notificar")
def notificar_alerta(alerta_id):
    from flask import abort as flask_abort, current_app
    if request.headers.get("X-Internal-Token") != current_app.config["WORKER_TOKEN"]: flask_abort(401)
    alerta=consultar("SELECT a.*,c.email paciente_email,m.valor,m.unidad FROM alertas a JOIN cuentas c ON c.id=a.paciente_id JOIN metricas m ON m.id=(SELECT MAX(m2.id) FROM metricas m2 WHERE m2.paciente_id=a.paciente_id AND m2.metrica=a.metrica) WHERE a.id=%s AND a.activa=1", (alerta_id,), uno=True)
    if not alerta: flask_abort(404)
    correo.enviar(alerta["paciente_email"], "Alerta de salud HealthSync", f"Su métrica {alerta['metrica']} registró {alerta['valor']} {alerta['unidad']}.")
    if alerta["profesional_id"]:
        prof=consultar("SELECT email FROM cuentas WHERE id=%s AND estado='activo'", (alerta["profesional_id"],), uno=True)
        if prof: correo.enviar(prof["email"], "Alerta de salud de paciente", f"Una métrica compartida registró {alerta['valor']} {alerta['unidad']}.")
    ejecutar("UPDATE alertas SET ultimo_disparo=NOW() WHERE id=%s", (alerta_id,)); confirmar(); return jsonify(notificado=True)
