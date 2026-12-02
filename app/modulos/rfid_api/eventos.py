# app/modulos/rfid_api/eventos.py — Equipo E2
# Memoria de corto plazo para el monitor de E3:
# últimas lecturas (aceptadas o rechazadas) y último latido de cada carril.
# Vive en la memoria del servidor: al reiniciarlo se vacía.

from collections import deque
from itertools import count

SEGUNDOS_EN_LINEA = 90  # Un carril sin latido en 90 s se muestra sin conexión.

_eventos = deque(maxlen=50)  # Los 50 eventos más recientes.
_siguiente_id = count(1)

_latidos = {}  # {carril: datetime del último latido o lectura}


def registrar_evento(tipo, carril, momento, **datos):
    """
    Registra una lectura para el monitor.

    tipo: entrada | salida | repetida | desconocida | rechazada.
    datos: uid, alumno, estatus, origen, mensaje.
    """

    evento = {
        "id": next(_siguiente_id),
        "tipo": tipo,
        "carril": int(carril) if carril else None,
        "momento": momento,
        **datos
    }

    _eventos.append(evento)

    # Toda lectura actualiza el último latido del carril.
    if carril:
        _latidos[int(carril)] = momento

    return evento


def eventos_desde(ultimo_id=0):
    """
    Devuelve los eventos con ID mayor al indicado,
    del más reciente al más antiguo.
    """

    return [
        evento
        for evento in reversed(_eventos)
        if evento["id"] > ultimo_id
    ]


def ultima_desconocida():
    """
    Devuelve la última tarjeta NO registrada que se pasó.
    E3 utiliza este dato para permitir el registro de la tarjeta.
    """

    for evento in reversed(_eventos):
        if evento["tipo"] == "desconocida":
            return evento

    return None


def registrar_latido(carril, momento):
    """
    Actualiza el último latido de un carril.
    Los carriles válidos son del 1 al 9.
    """

    if carril:
        carril = int(carril)

        if 1 <= carril <= 9:
            _latidos[carril] = momento


def estado_carriles(momento):
    """
    Devuelve el estado de los carriles.

    Ejemplo:
    [
        {"carril": 1, "en_linea": True, "hace_seg": 12},
        {"carril": 2, "en_linea": False, "hace_seg": 120}
    ]
    """

    resultado = []

    for carril in range(1, 10):
        ultimo_latido = _latidos.get(carril)

        if ultimo_latido is None:
            resultado.append({
                "carril": carril,
                "en_linea": False,
                "hace_seg": None
            })
            continue

        diferencia = (momento - ultimo_latido).total_seconds()

        hace_seg = max(0, int(diferencia))

        resultado.append({
            "carril": carril,
            "en_linea": diferencia <= SEGUNDOS_EN_LINEA,
            "hace_seg": hace_seg
        })

    return resultado
