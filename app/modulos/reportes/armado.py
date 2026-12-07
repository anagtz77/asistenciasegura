# app/modulos/reportes/armado.py
# Equipo E5: Junta las consultas y los cálculos en UN diccionario por reporte.
from datetime import timedelta
from . import consultas_reportes as q
from .calculos import DIAS, ESTATUS, LETRA, en_riesgo, porcentaje_asistencia, totales


def reporte_grupo(grupo_id, desde, hasta):
    grupo = q.grupo_por_id(grupo_id)
    if not grupo:
        return None

    filas_raw = q.resumen_grupo(grupo_id, desde, hasta)
    registros = q.registros_grupo(grupo_id, desde, hasta)

    fechas = sorted({r["fecha"] for r in registros})
    columnas_dias = [
        {"fecha": f, "etiqueta": f"{DIAS[f.weekday()]} {f.day:02d}"}
        for f in fechas
    ]
    mapa_registros = {(r["alumno_id"], r["fecha"]): r["estatus"] for r in registros}

    filas = []
    alumnos_riesgo = []
    for f in filas_raw:
        conteo = {e: int(f[e]) for e in ESTATUS}
        pct = porcentaje_asistencia(conteo)
        riesgo = en_riesgo(conteo)
        nombre_completo = f"{f['apellidos']} {f['nombre']}"

        detalle_dias = []
        for fecha in fechas:
            est = mapa_registros.get((f["alumno_id"], fecha))
            detalle_dias.append({
                "estatus": est,
                "letra": LETRA[est] if est else "-",
            })

        fila = {
            "alumno_id": f["alumno_id"],
            "matricula": f["matricula"],
            "nombre_completo": nombre_completo,
            **conteo,
            "porcentaje": pct,
            "en_riesgo": riesgo,
            "dias": detalle_dias,
        }
        filas.append(fila)
        if riesgo:
            alumnos_riesgo.append(fila)

    tot = totales(filas)

    return {
        "grupo": grupo,
        "desde": desde,
        "hasta": hasta,
        "dias_con_registros": len(fechas),
        "columnas_dias": columnas_dias,
        "filas": filas,
        "totales": tot,
        "alumnos_riesgo": alumnos_riesgo,
    }


def reporte_alumno(alumno_id, desde, hasta):
    alumno = q.datos_alumno(alumno_id)
    if not alumno:
        return None

    historial_raw = q.historial_alumno(alumno_id, desde, hasta)
    avisos = q.avisos_alumno(alumno_id, desde, hasta)

    conteo = {e: 0 for e in ESTATUS}
    historial = []
    for h in historial_raw:
        est = h["estatus"]
        if est in conteo:
            conteo[est] += 1
        f = h["fecha"]
        historial.append({
            **h,
            "dia_nombre": DIAS[f.weekday()],
        })

    pct = porcentaje_asistencia(conteo)
    tutor = "Sin tutor registrado"
    if alumno.get("tutor_nombre"):
        tutor = f"{alumno['tutor_nombre']} {alumno.get('tutor_apellidos') or ''}".strip()

    return {
        "alumno": alumno,
        "tutor": tutor,
        "desde": desde,
        "hasta": hasta,
        "dias_registrados": len(historial),
        "conteo": conteo,
        "porcentaje": pct,
        "historial": historial,
        "avisos": avisos,
    }


def nombre_archivo(prefijo, clave, desde, hasta, extension):
    return f"reporte_{prefijo}_{clave}_{desde.isoformat()}_{hasta.isoformat()}.{extension}"