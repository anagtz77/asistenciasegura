# app/modulos/rfid_panel/validaciones.py  —  Equipo E3
# Limpia y revisa el UID que se escribe o se toma del lector antes de guardarlo.
import re

from . import consultas_credenciales as q

PATRON_UID = re.compile(r"^[0-9A-F]{8,20}$")   # el mismo formato que valida E2 en la API


def limpiar_uid(texto):
    """'a1:b2 c3-d4' -> 'A1B2C3D4' (a veces se copian con separadores)."""
    return re.sub(r"[\s:\-]", "", texto or "").upper()


def validar_uid(uid, excepto_credencial_id=None):
    """Regresa el mensaje de error, o None si el UID se puede usar.
    Revisa el formato y que la tarjeta no la tenga otro alumno ni esté en el lote de préstamo."""
    if not PATRON_UID.match(uid):
        return "El UID son de 8 a 20 caracteres hexadecimales (0-9 y A-F), por ejemplo A1B2C3D4."
    quien = q.uid_en_uso(uid, excepto_credencial_id)
    if quien:
        return f"Esa tarjeta ya está asignada a {quien}."
    return None
