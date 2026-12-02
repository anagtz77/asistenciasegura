
# app/modulos/rfid_api/routes.py — Equipo E2: API que recibe las lecturas del ESP32
# Este archivo es de E2. Solo E2 lo modifica.
#
# CONTRATO DE LA API:
# POST /api/lecturas
# Encabezado: X-Clave-Dispositivo: <CLAVE_DISPOSITIVO del .env>
# Cuerpo JSON: {"uid": "A1B2C3D4", "carril": 2}
# La HORA la pone el servidor, nunca el ESP32.

import hmac
import re

from flask import (
    Blueprint,
    current_app,
    flash,
    jsonify,
    redirect,
    request
)

from app.comun.auth import rol_requerido
from app.comun.consultas import alumno_por_uid
from app.comun.tiempo import ahora

from . import consultas_rfid as q
from . import eventos
from .registro import cerrar_dia, registrar_lectura


bp = Blueprint("rfid_api", __name__)

PATRON_UID = re.compile(r"^[0-9A-F]{8,20}$")


def _dispositivo_autorizado():
    """Compara la clave sin filtrar información por el tiempo de respuesta."""

    clave = current_app.config.get("CLAVE_DISPOSITIVO", "")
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
    """Recibe, valida y registra una lectura RFID del ESP32."""

    # 1. Verificar que el dispositivo esté autorizado.
    if not _dispositivo_autorizado():
        return jsonify({
            "ok": False,
            "error": "Dispositivo no autorizado"
        }), 401

    # 2. Verificar que la petición contenga JSON válido.
    if not request.is_json:
        return jsonify({
            "ok": False,
            "error": "Se requiere un cuerpo JSON"
        }), 400

    datos = request.get_json(silent=True)

    if not isinstance(datos, dict):
        return jsonify({
            "ok": False,
            "error": "JSON inválido"
        }), 400

    uid = datos.get("uid")
    carril = _carril(datos.get("carril"))

    # 3. Limpiar el UID.
    if not isinstance(uid, str) or carril is None:
        return jsonify({
            "ok": False,
            "error": "Faltan datos: uid y carril"
        }), 400

    uid = "".join(uid.strip().upper().replace(":", "").split())

    # 4. Validar el formato hexadecimal del UID.
    if not PATRON_UID.fullmatch(uid):
        return jsonify({
            "ok": False,
            "error": "Formato de UID inválido"
        }), 400

    # 5. Obtener la fecha y hora del servidor.
    momento = ahora()
    hoy = momento.date()

    # 6. Primero buscar si es una credencial registrada.
    alumno = alumno_por_uid(uid)

    if alumno is not None:
        codigo, respuesta = registrar_lectura(
            alumno,
            "RFID",
            carril,
            uid
        )

        return jsonify(respuesta), codigo

    # 7. Si no es credencial, buscar una tarjeta de préstamo del día.
    alumno = q.alumno_por_prestamo(uid, hoy)

    if alumno is not None:
        codigo, respuesta = registrar_lectura(
            alumno,
            "Préstamo",
            carril,
            uid
        )

        return jsonify(respuesta), codigo

    # 8. Si no se reconoce la tarjeta, guardar el evento.
    eventos.registrar_evento(
        "desconocida",
        carril,
        momento,
        uid=uid,
        mensaje="Credencial no registrada"
    )

    return jsonify({
        "ok": False,
        "error": "Credencial no registrada"
    }), 404


@bp.route("/latido", methods=["POST"])
def latido():
    """El ESP32 avisa cada 30 segundos que sigue encendido."""

    # Verificar autorización.
    if not _dispositivo_autorizado():
        return jsonify({
            "ok": False,
            "error": "Dispositivo no autorizado"
        }), 401

    if not request.is_json:
        return jsonify({
            "ok": False,
            "error": "Se requiere un cuerpo JSON"
        }), 400

    datos = request.get_json(silent=True)

    if not isinstance(datos, dict):
        return jsonify({
            "ok": False,
            "error": "JSON inválido"
        }), 400

    carril = _carril(datos.get("carril"))

    if carril is None:
        return jsonify({
            "ok": False,
            "error": "Carril inválido"
        }), 400

    # Actualizar el último latido del carril.
    momento = ahora()
    eventos.registrar_latido(carril, momento)

    return jsonify({
        "ok": True,
        "mensaje": "Latido recibido",
        "carril": carril
    }), 200

# ---------------------------------------------------------------- Faltas del día

@bp.route("/cerrar-dia", methods=["POST"])
@rol_requerido("Administrador")
def cerrar_el_dia():
    """Cierra el día y registra las faltas correspondientes."""

    cantidad = cerrar_dia()

    # Si viene de una petición JSON, responder con JSON.
    if request.is_json:
        return jsonify({
            "ok": True,
            "mensaje": "Cierre del día realizado correctamente",
            "faltas_registradas": cantidad
        }), 200

    # Si viene de un formulario, mostrar un mensaje y regresar.
    flash(
        f"Cierre del día realizado. Se registraron {cantidad} faltas.",
        "success"
    )

    return redirect(request.referrer or "/")

# ---------------------------------------------------------------- Datos para el monitor de E3

@bp.route("/eventos", methods=["GET"])
@rol_requerido("Administrador", "Orientadora")
def ver_eventos():
    """Entrega los eventos nuevos al monitor de E3."""

    try:
        ultimo_id = int(request.args.get("desde", 0))

        if ultimo_id < 0:
            raise ValueError

    except (TypeError, ValueError):
        return jsonify({
            "ok": False,
            "error": "El ID del último evento es inválido"
        }), 400

    lista = eventos.eventos_desde(ultimo_id)

    # Convertir fechas para que puedan enviarse como JSON.
    resultado = []

    for evento in lista:
        dato = evento.copy()

        if dato.get("momento") is not None:
            dato["momento"] = dato["momento"].isoformat()

        resultado.append(dato)

    return jsonify({
        "ok": True,
        "eventos": resultado
    }), 200


@bp.route("/carriles", methods=["GET"])
@rol_requerido("Administrador", "Orientadora")
def ver_carriles():
    """Devuelve el estado de conexión de los nueve carriles."""

    momento = ahora()

    carriles = eventos.estado_carriles(momento)

    return jsonify({
        "ok": True,
        "carriles": carriles
    }), 200
