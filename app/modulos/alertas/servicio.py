#avisar_incidencia(registro_id): 1) lee los datos; si el estatus no es una incidencia, termina. 2) Si ya hay 
#aviso de ese registro y tipo, termina. 3) Arma el mensaje (en Salida anticipada usa la hora_salida). 4) Inserta el 
#aviso como Pendiente. 5) Si no hay teléfono, lo marca Fallido. 6) Si hay, envía y lo marca Enviado o Fallido. 

#Se guarda antes de enviar: si el servidor se cae a la mitad, en el historial queda un Pendiente que se puede reenviar, en vez de perderse. 
# app/modulos/alertas/servicio.py  —  Equipo E4
#
# CONTRATO E2 → E4 (no se cambia sin avisar a la maestra):
#     from app.modulos.alertas.servicio import avisar_incidencia
#     avisar_incidencia(registro_id)
# E2 la llama justo después de guardar un Retardo, una Salida anticipada o una Falta.
# Regresa el notificacion_id (o None si no tocaba avisar). Puede lanzar excepciones:
# E2 la envuelve en try/except para que WhatsApp caído no detenga la puerta.
# app/modulos/alertas/servicio.py  —  Equipo E4
#
# CONTRATO E2 → E4 (no se cambia sin avisar a la maestra):
#     from app.modulos.alertas.servicio import avisar_incidencia
#     avisar_incidencia(registro_id)
# E2 la llama justo después de guardar un Retardo, una Salida anticipada o una Falta.
# Regresa el notificacion_id (o None si no tocaba avisar). Puede lanzar excepciones:
# E2 la envuelve en try/except para que WhatsApp caído no detenga la puerta.
from datetime import date

from app.comun.tiempo import ahora

from . import consultas_alertas as q
from . import whatsapp
from .mensajes import INCIDENCIAS, armar_mensaje


def _hhmm(td):
    if td is None:
        return None
    minutos = int(td.total_seconds()) // 60
    return f"{minutos // 60:02d}:{minutos % 60:02d}"


def _hora_para_incidencia(tipo, datos):
    if tipo == "Salida anticipada":
        return _hhmm(datos.get("hora_salida")) or _hhmm(datos.get("hora_entrada"))
    if tipo == "Retardo":
        return _hhmm(datos.get("hora_entrada"))
    return None


def _enviar_y_marcar(notificacion_id, telefono, mensaje, parametros=()):
    telefono_limpio = (telefono or "").strip()
    if not telefono_limpio:
        q.actualizar_envio(notificacion_id, "Fallido", ahora())
        return False, "Sin teléfono del tutor"

    ok, detalle = whatsapp.enviar(telefono_limpio, mensaje, parametros=parametros)
    nuevo_estatus = "Enviado" if ok else "Fallido"
    q.actualizar_envio(notificacion_id, nuevo_estatus, ahora())
    return ok, detalle


def avisar_incidencia(registro_id):
    datos = q.datos_para_aviso(registro_id)
    if not datos:
        return None

    tipo = datos.get("estatus_asistencia")
    if tipo not in INCIDENCIAS:
        return None

    if q.aviso_existente(registro_id, tipo):
        return None

    hora = _hora_para_incidencia(tipo, datos)
    mensaje = armar_mensaje(
        tipo=tipo,
        alumno=datos["alumno_nombre"],
        fecha=datos["fecha"],
        hora=hora,
    )

    notificacion_id = q.insertar_aviso(
        alumno_id=datos["alumno_id"],
        registro_id=registro_id,
        tipo=tipo,
        mensaje=mensaje,
        momento=ahora(),
    )

    parametros = (datos["alumno_nombre"], tipo, hora or "")
    _enviar_y_marcar(notificacion_id, datos.get("telefono_tutor"), mensaje, parametros=parametros)
    return notificacion_id


def reenviar(notificacion_id):
    """Vuelve a mandar un aviso Fallido o Pendiente. Devuelve (ok, detalle)."""
    aviso = q.aviso_por_id(notificacion_id)
    if not aviso:
        return False, "Aviso no encontrado"

    if aviso.get("estatus") == "Enviado":
        return True, "El aviso ya fue enviado"

    parametros = (aviso.get("alumno_nombre", ""), aviso.get("tipo", ""), "")
    return _enviar_y_marcar(
        notificacion_id=notificacion_id,
        telefono=aviso.get("telefono_tutor"),
        mensaje=aviso.get("mensaje", ""),
        parametros=parametros,
    )


def enviar_prueba(telefono, tipo):
    """Mensaje de ejemplo a un teléfono verificado. No se guarda en el historial."""
    mensaje = armar_mensaje(
        tipo=tipo,
        alumno="Alumno de Prueba",
        fecha=date.today(),
        hora="07:20" if tipo in ("Retardo", "Salida anticipada") else None,
    )
    return whatsapp.enviar(telefono, mensaje, parametros=("Alumno de Prueba", tipo, "07:20"))