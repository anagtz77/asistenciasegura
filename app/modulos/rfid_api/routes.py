# app/modulos/rfid_api/routes.py  —  Equipo E2: API que recibe las lecturas del ESP32
# Este archivo es de E2. Solo E2 lo modifica.
#
# CONTRATO DE LA API (no se cambia sin avisar a la maestra):
#   POST /api/lecturas
#   Encabezado:  X-Clave-Dispositivo: <CLAVE_DISPOSITIVO del .env>
#   Cuerpo JSON: {"uid": "A1B2C3D4", "carril": 2}
#   La HORA la pone el servidor, nunca el ESP32.
#   Respuestas:
#     200 {"ok": true, "accion": "entrada" | "salida" | "repetida", "alumno": "...", "estatus": "Puntual"}
#     400 {"ok": false, "error": "Faltan datos: uid y carril"}
#     401 {"ok": false, "error": "Dispositivo no autorizado"}
#     404 {"ok": false, "error": "Credencial no registrada"}
#     409 {"ok": false, "error": "El grupo no tiene clases hoy"}
import hmac
import re
 
from flask import Blueprint, current_app, flash, jsonify, redirect, request, url_for
 
from app.comun.auth import rol_requerido
from app.comun.consultas import alumno_por_uid
 
from . import consultas_rfid as q
from . import eventos
from .registro import TURNOS, ahora, cerrar_dia, registrar_lectura
 
bp = Blueprint("rfid_api", __name__)
 
PATRON_UID = re.compile(r"^[0-9A-F]{8,20}$")   # 4 a 10 bytes en hexadecimal
 
def _dispositivo_autorizado():
    """Compara la clave sin filtrar información por el tiempo de respuesta."""
    clave = current_app.config["CLAVE_DISPOSITIVO"]
    recibida = request.headers.get("X-Clave-Dispositivo", "")
    return bool(clave) and hmac.compare_digest(recibida, clave)
 
def _carril(valor):
    try:
        carril = int(valor)
    except (TypeError, ValueError):
        return None
    return carril if 1 <= carril <= 9 else None
 
# ---------------------------------------------------------------- PI-06 a PI-10, PI-18
@bp.route("/lecturas", methods=["POST"])
def recibir_lectura():
    if not _dispositivo_autorizado():
        return jsonify(ok=False, error="Dispositivo no autorizado"), 401

    datos = request.get_json(silent=True) or {}
    uid = str(datos.get("uid", "")).strip().upper().replace(":", "").replace(" ", "")
    carril = _carril(datos.get("carril"))
    if not uid or carril is None:
        return jsonify(ok=False, error="Faltan datos: uid y carril"), 400
    if not PATRON_UID.match(uid):
        return jsonify(ok=False, error="UID con formato no válido"), 400

    # 1) ¿Es la credencial de un alumno?  2) ¿Es una tarjeta de préstamo de HOY?
    alumno, origen = alumno_por_uid(uid), "RFID"
    if alumno is None:
        alumno, origen = q.alumno_por_prestamo(uid, ahora().date()), "Préstamo"
    if alumno is None:
        eventos.registrar_evento("desconocida", carril, ahora(), id_lectura=uid, mensaje="Credencial no registrada")
        return jsonify(ok=False, error="Credencial no registrada"), 404

    codigo, respuesta = registrar_lectura(alumno, origen, carril, uid)
    return jsonify(respuesta), codigo
 
@bp.route("/latido", methods=["POST"])
def latido():
    """El ESP32 avisa cada 30 s que sigue encendido: {"carril": 2}."""
    if not _dispositivo_autorizado():
        return jsonify(ok=False, error="Dispositivo no autorizado"), 401
    carril = _carril((request.get_json(silent=True) or {}).get("carril"))
    if carril is None:
        return jsonify(ok=False, error="Falta el carril"), 400
    momento = ahora()
    eventos.registrar_latido(carril, momento)
    return jsonify(ok=True, hora=momento.strftime("%H:%M:%S"))
 
# ---------------------------------------------------------------- Faltas del día
@bp.route("/cerrar-dia", methods=["POST"])
@rol_requerido("Administrador")
def cerrar_el_dia():
    datos = request.get_json(silent=True) if request.is_json else request.form
    turno = (datos or {}).get("turno")
    if turno not in TURNOS:
        if request.is_json:
            return jsonify(ok=False, error="Indique el turno: Matutino o Vespertino"), 400
        flash("Indique qué turno quiere cerrar.", "error")
        return redirect(request.referrer or url_for("login.panel"))
    total = cerrar_dia(turno)
    if request.is_json:
        return jsonify(ok=True, turno=turno, faltas=total)
    flash(f"Turno {turno} cerrado: se registraron {total} falta(s).", "exito" if total else "info")
    return redirect(request.referrer or url_for("login.panel"))
 
# ---------------------------------------------------------------- Datos para el monitor de E3
@bp.route("/eventos")
@rol_requerido("Administrador", "Orientadora")
def ver_eventos():
    desde = request.args.get("desde", 0, type=int)
    return jsonify(eventos=eventos.eventos_desde(desde),
                   ultima_desconocida=eventos.ultima_desconocida())
 
@bp.route("/carriles")
@rol_requerido("Administrador", "Orientadora")
def ver_carriles():
    return jsonify(carriles=eventos.estado_carriles(ahora()), hora=ahora().strftime("%H:%M:%S"))
