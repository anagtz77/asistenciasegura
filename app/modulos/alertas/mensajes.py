# app/modulos/alertas/mensajes.py  —  Equipo E4
# Texto de cada aviso. Se dirige al tutor de "usted" (Guía de estilos, "Voz y textos").
# Máximo 500 caracteres: es el tamaño de notificacion.mensaje.
INCIDENCIAS = ("Retardo", "Falta", "Salida anticipada")  # Puntual y Falta justificada NO se avisan

PLANTILLAS = {
    "Retardo": (
        "AsistenciaSegura CECyTEM: {alumno} registró RETARDO hoy {fecha} a las {hora}. "
        "Si tiene dudas, comuníquese con Orientación."
    ),
    "Falta": (
        "AsistenciaSegura CECyTEM: {alumno} no registró su entrada hoy {fecha}; se marcó FALTA. "
        "Si la falta tiene justificante, entréguelo en Orientación."
    ),
    "Salida anticipada": (
        "AsistenciaSegura CECyTEM: {alumno} registró SALIDA ANTICIPADA hoy {fecha} a las {hora}. "
        "Si usted no la autorizó, comuníquese con Orientación."
    ),
}


def armar_mensaje(tipo, alumno, fecha, hora=None):
    """tipo: uno de INCIDENCIAS. fecha: date. hora: texto '07:15' o None."""
    if tipo not in INCIDENCIAS:
        raise ValueError(f"Tipo de incidencia no válido para aviso: {tipo}")

    fecha_texto = fecha.strftime("%d/%m/%Y") if hasattr(fecha, "strftime") else str(fecha)
    hora_texto = hora if hora else "sin hora registrada"

    mensaje = PLANTILLAS[tipo].format(
        alumno=str(alumno).strip(),
        fecha=fecha_texto,  
        hora=hora_texto,
    )

    return mensaje[:500]


