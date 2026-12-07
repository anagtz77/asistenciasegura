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
# app/modulos/alertas/servicio.py  —  Equipo E4
#
# CONTRATO E2 → E4 (no se cambia sin avisar a la maestra):
#     from app.modulos/alertas/servicio import avisar_incidencia
#     avisar_incidencia(registro_id)
# E2 la llama justo después de guardar un Retardo, una Salida anticipada o una Falta.
# Regresa el notificacion_id (o None si no tocaba avisar). Puede lanzar excepciones:
# E2 la envuelve en try/except para que WhatsApp caído no detenga la puerta.
from app.comun.tiempo import ahora

from . import consultas_alertas as q
from . import whatsapp
from .mensajes import INCIDENCIAS, armar_mensaje

def _hhmm(td):
    if td is None:
        return None
    minutos = int(td.total_seconds()) // 60
    return f"{minutos // 60:02d}:{minutos % 60:02d}"

def _enviar_y_marcar(notificacion_id, telefono, mensaje, parametros):
    ok, detalle = whatsapp.enviar(telefono, mensaje, parametros)
    q.actualizar_envio(notificacion_id, "Enviado" if ok else "Fallido", ahora())
    return ok, detalle

def avisar_incidencia(registro_id):
    datos = q.datos_para_aviso(registro_id)
    if datos is None or datos["estatus"] not in INCIDENCIAS:
        return None                                     # Puntual / Falta justificada: no se avisa
    if q.aviso_existente(registro_id, datos["estatus"]):
        return None                                     # PI-08: ya se avisó esta incidencia
    hora = _hhmm(datos["hora_salida"] if datos["estatus"] == "Salida anticipada" else datos["hora_entrada"])
    mensaje = armar_mensaje(datos["estatus"], datos["alumno"], datos["fecha"], hora)
    notificacion_id = q.insertar_aviso(datos["alumno_id"], registro_id, datos["estatus"], mensaje, ahora())

    if not datos["telefono_whatsapp"]:                  # alumno sin tutor registrado
        q.actualizar_envio(notificacion_id, "Fallido", ahora())
        return notificacion_id
    _enviar_y_marcar(notificacion_id, datos["telefono_whatsapp"], mensaje,
                     (datos["alumno"], datos["estatus"], hora or datos["fecha"].strftime("%d/%m/%Y")))
    return notificacion_id

def reenviar(notificacion_id):
    """Vuelve a mandar un aviso Fallido o Pendiente. Devuelve (ok, detalle)."""
    aviso = q.aviso_por_id(notificacion_id)
    if aviso is None:
        return False, "El aviso no existe"
    if aviso["estatus_envio"] == "Enviado":
        return False, "Ese aviso ya se envió"
    if not aviso["telefono_whatsapp"]:
        return False, "El alumno no tiene tutor con teléfono registrado"
    return _enviar_y_marcar(notificacion_id, aviso["telefono_whatsapp"], aviso["mensaje"],
                            (aviso["alumno"], aviso["tipo"], aviso["fecha_hora_envio"].strftime("%d/%m/%Y")))

def enviar_prueba(telefono, tipo):
    """Mensaje de ejemplo a un teléfono verificado. No se guarda en el historial."""
    hoy = ahora()
    texto = armar_mensaje(tipo, "Alumno de Prueba", hoy.date(), hoy.strftime("%H:%M"))
    return whatsapp.enviar(telefono, "[PRUEBA] " + texto, ("Alumno de Prueba", tipo, hoy.strftime("%H:%M")))