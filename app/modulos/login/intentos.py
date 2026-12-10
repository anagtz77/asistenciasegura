# app/modulos/login/intentos.py  —  Equipo E1
# Bloqueo temporal después de varios intentos fallidos de inicio de sesión (RF-LOG-03).
# Se guarda en memoria del servidor: si el servidor se reinicia, los contadores vuelven a cero.
import math
from datetime import datetime, timedelta

MAX_INTENTOS = 3        # intentos fallidos permitidos
MINUTOS_BLOQUEO = 5     # minutos que dura el bloqueo

_fallos = {}            # {"correo": {"veces": 2, "bloqueado_hasta": datetime | None}}


def _clave(correo):
    return (correo or "").strip().lower()


def minutos_de_bloqueo(correo):
    """Devuelve los minutos que faltan de bloqueo, o 0 si el correo puede intentar."""
    registro = _fallos.get(_clave(correo))
    if not registro or not registro["bloqueado_hasta"]:
        return 0
    faltan = (registro["bloqueado_hasta"] - datetime.now()).total_seconds()
    if faltan <= 0:                       # el bloqueo ya pasó: vuelve a tener 3 intentos
        _fallos.pop(_clave(correo), None)
        return 0
    return math.ceil(faltan / 60)


def registrar_fallo(correo):
    """Suma un intento fallido. Devuelve cuántos intentos le quedan (0 = se bloqueó)."""
    registro = _fallos.setdefault(_clave(correo), {"veces": 0, "bloqueado_hasta": None})
    registro["veces"] += 1
    if registro["veces"] >= MAX_INTENTOS:
        registro["bloqueado_hasta"] = datetime.now() + timedelta(minutes=MINUTOS_BLOQUEO)
        return 0
    return MAX_INTENTOS - registro["veces"]


def limpiar(correo):
    """Se llama cuando el inicio de sesión es correcto."""
    _fallos.pop(_clave(correo), None)
