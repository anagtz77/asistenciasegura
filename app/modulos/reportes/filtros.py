# app/modulos/reportes/filtros.py
# Equipo E5: Lee y valida el rango de fechas de los reportes.
from datetime import date, timedelta
from app.comun.tiempo import ahora

MAX_DIAS = 120  # un rango más largo hace lento el reporte y el PDF sale de muchas páginas


def rango_de_fechas(args):
    """Devuelve (desde, hasta, error). Sin fechas: del lunes de esta semana a hoy."""
    hoy = ahora().date()
    desde_str = (args.get("desde") or "").strip()
    hasta_str = (args.get("hasta") or "").strip()

    if not desde_str and not hasta_str:
        desde = hoy - timedelta(days=hoy.weekday())
        return desde, hoy, None

    try:
        desde = date.fromisoformat(desde_str) if desde_str else hoy - timedelta(days=hoy.weekday())
        hasta = date.fromisoformat(hasta_str) if hasta_str else hoy
    except ValueError:
        return None, None, "Formato de fecha no válido."

    if desde > hasta:
        return None, None, "La fecha inicial es posterior a la final."

    if (hasta - desde).days > MAX_DIAS:
        return None, None, f"El rango máximo permitido es de {MAX_DIAS} días."

    return desde, hasta, None