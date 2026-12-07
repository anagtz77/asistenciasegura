# app/modulos/rfid_api/eventos.py  —  Equipo E2
# Memoria de corto plazo para el monitor de E3: últimas lecturas (aceptadas o rechazadas)
# y el último "latido" de cada carril. Vive en la memoria del servidor: al reiniciarlo se vacía.
from collections import deque
from itertools import count
 
SEGUNDOS_EN_LINEA = 90          # un carril sin latido en 90 s se muestra "sin conexión"
 
_eventos = deque(maxlen=50)     # los 50 más recientes
_siguiente_id = count(1)
_latidos = {}                   # {carril: datetime del último latido o lectura}
 
def registrar_evento(tipo, carril, momento, **datos):
    """tipo: entrada | salida | repetida | desconocida | rechazada.
    datos: uid, alumno, estatus, origen, mensaje."""
    evento = {"id": next(_siguiente_id), "tipo": tipo, "carril": carril,
              "hora": momento.strftime("%H:%M:%S"), **datos}
    _eventos.appendleft(evento)
    registrar_latido(carril, momento)
    return evento
 
def eventos_desde(ultimo_id=0):
    """Eventos con id mayor que ultimo_id, del más reciente al más antiguo."""
    return [e for e in _eventos if e["id"] > ultimo_id]
 
def ultima_desconocida():
    """La última tarjeta NO registrada que se pasó (E3 la usa para dar de alta)."""
    return next((e for e in _eventos if e["tipo"] == "desconocida"), None)
 
def registrar_latido(carril, momento):
    if carril:                  # los carriles válidos son del 1 al 9
        _latidos[int(carril)] = momento
 
def estado_carriles(momento):
    """[{"carril": 1, "en_linea": True, "hace_seg": 12}, ...] ordenado por carril."""
    salida = []
    for carril, visto in sorted(_latidos.items()):
        hace = int((momento - visto).total_seconds())
        salida.append({"carril": carril, "en_linea": hace <= SEGUNDOS_EN_LINEA, "hace_seg": hace})
    return salida
