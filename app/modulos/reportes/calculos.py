# app/modulos/reportes/calculos.py
# Equipo E5: Cuentas del reporte. Sin SQL ni Flask: funciones puras, fáciles de probar.
ESTATUS = ("Puntual", "Retardo", "Falta", "Falta justificada", "Salida anticipada")
LETRA = {"Puntual": "P", "Retardo": "R", "Falta": "F", "Falta justificada": "J", "Salida anticipada": "S"}
PRESENTES = ("Puntual", "Retardo", "Salida anticipada")  # sí vino a la escuela
UMBRAL_RIESGO = 3  # con 3 faltas (sin justificar) o más, el alumno se marca "en riesgo"
DIAS = ("lun", "mar", "mié", "jue", "vie", "sáb", "dom")


def porcentaje_asistencia(conteo):
    """% de días registrados en que vino. Las justificadas cuentan como día registrado, no como asistencia."""
    if not conteo:
        return None
    registrados = sum(conteo.get(e, 0) or 0 for e in ESTATUS)
    if registrados == 0:
        return None
    presentes = sum(conteo.get(e, 0) or 0 for e in PRESENTES)
    return round((presentes / registrados) * 100, 1)


def en_riesgo(conteo):
    if not conteo:
        return False
    return (conteo.get("Falta", 0) or 0) >= UMBRAL_RIESGO


def totales(filas):
    """Suma por estatus de todas las filas del reporte de grupo."""
    filas = filas or []
    res = {e: sum(f.get(e, 0) or 0 for f in filas) for e in ESTATUS}
    res["porcentaje"] = porcentaje_asistencia(res)
    return res


def texto_porcentaje(valor):
    if valor is None:
        return "-"
    try:
        return f"{float(valor):.1f} %"
    except (TypeError, ValueError):
        return "-"


def enmascarar(telefono):
    """'5215550000111' -> '52.......0111'. Los teléfonos de los tutores nunca salen completos."""
    if not telefono:
        return "Sin teléfono"
    telefono = str(telefono)
    if len(telefono) <= 6:
        return telefono
    return telefono[:2] + "." * (len(telefono) - 6) + telefono[-4:]


def hhmm(td):
    if td is None:
        return "-"
    try:
        minutos = int(td.total_seconds()) // 60
        return f"{minutos // 60:02d}:{minutos % 60:02d}"
    except AttributeError:
        return str(td)