
# app/modulos/rfid_api/registro.py — Equipo E2
# La lógica de la asistencia: qué estatus le toca a una lectura y qué se guarda.
# La HORA la pone el servidor (contrato de la Semana 0). El ESP32 nunca manda la hora.
from datetime import timedelta
import pymysql
from flask import current_app

from app.comun.consultas import horario_del_dia
from app.comun.tiempo import ahora  # hora de México
from . import consultas_rfid as q
from . import eventos


SEGUNDOS_ANTIRREBOTE = 120

INCIDENCIAS = ("Retardo", "Falta", "Salida anticipada")


def _como_timedelta(momento):
    return timedelta(
        hours=momento.hour,
        minutes=momento.minute,
        seconds=momento.second
    )


def calcular_estatus_entrada(hora, horario):
    """
    Puntual si llega antes o justo en el límite de tolerancia.
    Si supera el límite, se considera Retardo.

    hora: timedelta desde la medianoche.
    horario: fila de la tabla horario.
    """
    limite = horario["hora_entrada"] + timedelta(
        minutes=horario["tolerancia_min"]
    )

    if hora <= limite:
        return "Puntual"

    return "Retardo"


def _nombre(alumno):
    return f"{alumno['nombre']} {alumno['apellidos']}"


def _hhmm(td):
    minutos = int(td.total_seconds()) // 60
    return f"{minutos // 60:02d}:{minutos % 60:02d}"


def avisar(registro_id):
    """Pide a E4 el aviso de WhatsApp.NUNCA debe hacer fallar la lectura."""
    try:
        from app.modulos.alertas.servicio import avisar_incidencia
    except ImportError:
        return

    try:
        avisar_incidencia(registro_id)
    except Exception:  # noqa: BLE001
        current_app.logger.exception(
            "No se pudo avisar la incidencia %s",
            registro_id
        )


def registrar_lectura(alumno, origen, carril, identificador):
    """
    Registra la lectura de un alumno ya identificado.

    Devuelve:
        (codigo_http, respuesta_json)

    Orden de decisiones:
        1. Sin horario: 409.
        2. Sin registro: entrada.
        3. Con Falta: 409.
        4. Ya salió o está dentro del antirrebote: repetida.
        5. En otro caso: salida.
    """
    momento = ahora()
    fecha = momento.date()
    hora = _como_timedelta(momento)

    nombre = _nombre(alumno)

    # Buscar el horario correspondiente al día.
    horario = horario_del_dia(alumno["id"], fecha)

    if not horario:
        respuesta = {
            "ok": False,
            "mensaje": "El alumno no tiene horario asignado.",
            "alumno": nombre
        }

        eventos.registrar_evento(
            alumno=alumno,
            origen=origen,
            carril=carril,
            identificador=identificador,
            resultado="Sin horario"
        )

        return 409, respuesta

    # Buscar el registro de asistencia del día.
    registro = q.registro_del_dia(alumno["id"], fecha)

    # Si todavía no existe registro, se registra la entrada.
    if not registro:
        estatus = calcular_estatus_entrada(hora, horario)

        registro_id = q.registrar_entrada(
            alumno=alumno,
            fecha=fecha,
            hora=hora,
            estatus=estatus,
            origen=origen,
            carril=carril,
            identificador=identificador
        )

        eventos.registrar_evento(
            alumno=alumno,
            origen=origen,
            carril=carril,
            identificador=identificador,
            resultado="Entrada",
            estatus=estatus
        )

        if estatus in INCIDENCIAS:
            avisar(registro_id)

        return 201, {
            "ok": True,
            "mensaje": "Entrada registrada correctamente.",
            "alumno": nombre,
            "tipo": "Entrada",
            "estatus": estatus,
            "hora": _hhmm(hora)
        }

    # Si el alumno ya tiene una Falta, no se permite registrar entrada.
    if registro["estatus"] == "Falta":
        eventos.registrar_evento(
            alumno=alumno,
            origen=origen,
            carril=carril,
            identificador=identificador,
            resultado="Lectura rechazada: Falta"
        )

        return 409, {
            "ok": False,
            "mensaje": "El alumno ya tiene registrada una Falta.",
            "alumno": nombre
        }

    # Si ya registró salida, la lectura se considera repetida.
    if registro.get("hora_salida") is not None:
        eventos.registrar_evento(
            alumno=alumno,
            origen=origen,
            carril=carril,
            identificador=identificador,
            resultado="Lectura repetida: ya salió"
        )

        return 200, {
            "ok": True,
            "mensaje": "Lectura repetida. El alumno ya registró su salida.",
            "alumno": nombre,
            "repetida": True
        }

    # Comprobar el tiempo transcurrido desde la última lectura.
    ultima_lectura = registro.get("ultima_lectura")

    if ultima_lectura is not None:
        diferencia = (momento - ultima_lectura).total_seconds()

        if diferencia < SEGUNDOS_ANTIRREBOTE:
            eventos.registrar_evento(
                alumno=alumno,
                origen=origen,
                carril=carril,
                identificador=identificador,
                resultado="Lectura repetida: antirrebote"
            )

            return 200, {
                "ok": True,
                "mensaje": "Lectura repetida. Espere antes de volver a intentar.",
                "alumno": nombre,
                "repetida": True
            }

    # Si no es repetida, se registra la salida.
    q.registrar_salida(
        registro_id=registro["id"],
        hora=hora,
        origen=origen,
        carril=carril,
        identificador=identificador
    )

    eventos.registrar_evento(
        alumno=alumno,
        origen=origen,
        carril=carril,
        identificador=identificador,
        resultado="Salida"
    )

    return 200, {
        "ok": True,
        "mensaje": "Salida registrada correctamente.",
        "alumno": nombre,
        "tipo": "Salida",
        "hora": _hhmm(hora)
    }


def cerrar_dia(fecha=None):
    """
    Pone Falta (origen Sistema) a quien tenía clase y no pasó su credencial.

    Devuelve la cantidad de faltas registradas.
    """
    if fecha is None:
        fecha = ahora().date()

    alumnos = q.alumnos_sin_registro(fecha)

    faltas = 0

    for alumno in alumnos:
        registro_id = q.registrar_falta(
            alumno=alumno,
            fecha=fecha,
            origen="Sistema"
        )

        eventos.registrar_evento(
            alumno=alumno,
            origen="Sistema",
            carril=None,
            identificador=None,
            resultado="Falta"
        )

        avisar(registro_id)

        faltas += 1

    return faltas
