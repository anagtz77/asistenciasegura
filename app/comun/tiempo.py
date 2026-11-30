# app/comun/tiempo.py  🔒  La hora oficial del sistema: Ciudad de México (UTC−6).
#
# Render (y casi todos los servidores) trabajan en UTC. Si se usara datetime.now(),
# quien llega a las 06:55 quedaría registrado a las 12:55 y con Retardo.
# Por eso TODOS los equipos piden la hora así:
#
#     from app.comun.tiempo import ahora
#     momento = ahora()            # datetime de Ciudad de México
#     hoy = ahora().date()
#
# México dejó el horario de verano en 2022, así que UTC−6 es fijo todo el año.
# Si eso cambiara, solo se modifica este archivo.
from datetime import datetime, timedelta, timezone

ZONA_MEXICO = timezone(timedelta(hours=-6), "Ciudad de México")


def ahora():
    """Fecha y hora de Ciudad de México, sin zona horaria (así la guarda MySQL)."""
    return datetime.now(ZONA_MEXICO).replace(tzinfo=None)
