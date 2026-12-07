
# app/modulos/rfid_panel/validaciones.py
# Equipo 3 - AsistenciaSegura-CECyTEM
# Limpieza y validación de UID para tarjetas RFID.

import re

from . import consultas_credenciales as q


# ==========================================================
# LIMPIAR UID
# ==========================================================

def limpiar_uid(uid):
    """
    Convierte el UID a mayúsculas y elimina:
    dos puntos, guiones y espacios.

    Ejemplo:
    a1:b2 c3-d4 -> A1B2C3D4
    """

    if uid is None:
        return ""

    uid = str(uid).strip().upper()

    uid = re.sub(r"[:\-\s]", "", uid)

    return uid


# ==========================================================
# VALIDAR FORMATO DEL UID
# ==========================================================

def validar_formato_uid(uid):
    """
    Comprueba que el UID tenga entre 8 y 20
    caracteres hexadecimales.
    """

    uid = limpiar_uid(uid)

    patron = r"^[0-9A-F]{8,20}$"

    return bool(re.fullmatch(patron, uid))


# ==========================================================
# VALIDAR UID Y EVITAR DUPLICADOS
# ==========================================================

def validar_uid(uid, excepto=None):
    """
    Valida el UID antes de registrar una credencial.

    excepto:
    ID de la credencial que se está reponiendo.

    Regresa el UID limpio si es válido.
    Si existe un error, genera ValueError.
    """

    uid = limpiar_uid(uid)

    # Comprobar que no esté vacío
    if not uid:
        raise ValueError("Debes ingresar un UID.")

    # Comprobar formato
    if not validar_formato_uid(uid):
        raise ValueError(
            "El UID debe tener entre 8 y 20 caracteres "
            "hexadecimales."
        )

    # Comprobar que no esté registrado en otra tarjeta
    if q.uid_en_uso(
        uid,
        excepto_credencial_id=excepto
    ):
        raise ValueError(
            "Esta tarjeta RFID ya está registrada o en uso."
        )

    # En una reposición no se permite conservar
    # el mismo UID de la tarjeta anterior.
    if excepto is not None:

        credencial = q.credencial_por_id(excepto)

        if credencial is None:
            raise ValueError(
                "No se encontró la credencial que deseas reponer."
            )

        uid_anterior = limpiar_uid(credencial["uid"])

        if uid == uid_anterior:
            raise ValueError(
                "Para reponer la credencial debes utilizar "
                "una tarjeta RFID diferente."
            )

    return uid


# ==========================================================
# VALIDAR ETIQUETA DE PRÉSTAMO
# ==========================================================

def validar_etiqueta(etiqueta):
    """
    Comprueba que la etiqueta de préstamo sea válida.
    """

    if etiqueta is None:
        raise ValueError("Debes ingresar una etiqueta.")

    etiqueta = str(etiqueta).strip().upper()

    if not etiqueta:
        raise ValueError("La etiqueta no puede estar vacía.")

    if len(etiqueta) > 30:
        raise ValueError(
            "La etiqueta no puede superar los 30 caracteres."
        )

    return etiqueta
