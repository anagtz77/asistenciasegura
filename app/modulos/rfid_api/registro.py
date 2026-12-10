# app/modulos/rfid_api/registro.py  —  Equipo E2
# La lógica de la asistencia: qué estatus le toca a una lectura y qué se guarda.
# La HORA la pone el servidor (contrato de la Semana 0). El ESP32 nunca manda la hora.
from datetime import timedelta
 
import pymysql
from flask import current_app
 
from app.comun.consultas import horario_del_dia
from app.comun.tiempo import ahora   # hora de México (archivo de la maestra)
 
from . import consultas_rfid as q
from . import eventos
 
SEGUNDOS_ANTIRREBOTE = 120   # una segunda lectura antes de 2 min se toma como repetida
INCIDENCIAS = ("Retardo", "Falta", "Salida anticipada")
 
def _como_timedelta(momento):
    return timedelta(hours=momento.hour, minutes=momento.minute, seconds=momento.second)
 
def calcular_estatus_entrada(hora, horario):
    """Puntual si llega antes de hora_entrada + tolerancia (inclusive); si no, Retardo.
    hora: timedelta desde la medianoche. horario: fila de la tabla horario."""
    limite = horario["hora_entrada"] + timedelta(minutes=horario["tolerancia_min"])
    return "Puntual" if hora <= limite else "Retardo"
 
def _nombre(alumno):
    return f"{alumno['nombre']} {alumno['apellidos']}"
 
def _hhmm(td):
    minutos = int(td.total_seconds()) // 60
    return f"{minutos // 60:02d}:{minutos % 60:02d}"
 
def avisar(registro_id):
    """Pide a E4 el aviso de WhatsApp. NUNCA debe hacer fallar la lectura."""
    try:
        from app.modulos.alertas.servicio import avisar_incidencia   # contrato E2 → E4
    except ImportError:          # E4 todavía no está en main
        return
    try:
        avisar_incidencia(registro_id)
    except Exception:            # noqa: BLE001  WhatsApp caído no detiene la puerta
        current_app.logger.exception("No se pudo avisar la incidencia %s", registro_id)
 
def registrar_lectura(alumno, origen, carril, identificador):
    """Registra la lectura de un alumno ya identificado (por su credencial o por una tarjeta de préstamo).
    Devuelve (codigo_http, respuesta_json)."""
    momento = ahora()
    fecha, hora = momento.date(), _como_timedelta(momento)
    nombre = _nombre(alumno)

    horario = horario_del_dia(alumno["grupo_id"], momento.isoweekday())
    if horario is None:
        eventos.registrar_evento("rechazada", carril, momento, alumno=nombre, mensaje="Sin clases hoy")
        return 409, {"ok": False, "error": "El grupo no tiene clases hoy"}

    registro = q.registro_del_dia(alumno["alumno_id"], fecha)

    # 1) Primera lectura del día: ENTRADA
    if registro is None:
        estatus = calcular_estatus_entrada(hora, horario)
        try:
            registro_id = q.insertar_entrada(alumno["alumno_id"], horario["horario_id"], fecha, hora, estatus, origen)
        except pymysql.err.IntegrityError:   # dos lecturas al mismo tiempo: la otra ganó
            return 200, {"ok": True, "accion": "repetida", "alumno": nombre, "estatus": estatus}
        eventos.registrar_evento("entrada", carril, momento, alumno=nombre, estatus=estatus, id_lectura=identificador, origen=origen)
        if estatus in INCIDENCIAS:
            avisar(registro_id)
        return 200, {"ok": True, "accion": "entrada", "alumno": nombre, "estatus": estatus, "hora": _hhmm(hora)}

    # 2) Ya tiene Falta o Falta justificada (el día ya se cerró): no se cambia desde la puerta
    if registro["hora_entrada"] is None:
        eventos.registrar_evento("rechazada", carril, momento, alumno=nombre, mensaje=f"Ya tiene {registro['estatus']} hoy")
        return 409, {"ok": False, "error": f"Ya tiene {registro['estatus']} registrada hoy"}

    # 3) Ya salió, o la lectura llegó dentro del antirrebote: REPETIDA (no se guarda nada)
    if registro["hora_salida"] is not None or (hora - registro["hora_entrada"]).total_seconds() < SEGUNDOS_ANTIRREBOTE:
        eventos.registrar_evento("repetida", carril, momento, alumno=nombre, estatus=registro["estatus"], id_lectura=identificador, origen=origen)
        return 200, {"ok": True, "accion": "repetida", "alumno": nombre, "estatus": registro["estatus"]}

    # 4) Segunda lectura: SALIDA. Antes de la hora de salida cuenta como Salida anticipada.
    estatus = "Salida anticipada" if hora < horario["hora_salida"] else registro["estatus"]
    q.marcar_salida(registro["registro_id"], hora, estatus)
    eventos.registrar_evento("salida", carril, momento, alumno=nombre, estatus=estatus, id_lectura=identificador, origen=origen)
    if estatus == "Salida anticipada":
        avisar(registro["registro_id"])
    return 200, {"ok": True, "accion": "salida", "alumno": nombre, "estatus": estatus, "hora": _hhmm(hora)}
 
TURNOS = ("Matutino", "Vespertino")

def cerrar_dia(turno, fecha=None):
    """Pone Falta (origen Sistema) a quien del TURNO tenía clase y no pasó su credencial. Devuelve cuántas.
    Se cierra por turno: el matutino a mediodía, el vespertino en la tarde."""
    if turno not in TURNOS:
        raise ValueError(f"Turno no válido: {turno!r}")
    fecha = fecha or ahora().date()
    pendientes = q.alumnos_sin_registro(fecha, fecha.isoweekday(), turno)
    for fila in pendientes:
        registro_id = q.insertar_falta(fila["alumno_id"], fila["horario_id"], fecha)
        avisar(registro_id)
    return len(pendientes)
