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


TURNOS = ("Matutino", "Vespertino")


def filtros_cierre(args):
    """Para el cierre del día. Devuelve (fecha, turno, grupo_ids, error).
    Sin fecha: hoy. turno None = ambos turnos. grupo_ids vacío = todos los grupos del turno."""
    hoy = ahora().date()
    texto = (args.get("fecha") or "").strip()
    try:
        fecha = date.fromisoformat(texto) if texto else hoy
    except ValueError:
        return None, None, (), "Formato de fecha no válido."
    if fecha > hoy:
        return None, None, (), "No se puede hacer el cierre de un día que todavía no llega."
    turno = args.get("turno") or None
    if turno is not None and turno not in TURNOS:
        return None, None, (), "Turno no válido."
    grupo_ids = []
    for valor in args.getlist("grupo_id"):
        if valor.isdigit() and int(valor) not in grupo_ids:
            grupo_ids.append(int(valor))
    return fecha, turno, tuple(grupo_ids), None
