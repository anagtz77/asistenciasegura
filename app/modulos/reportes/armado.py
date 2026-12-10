# app/modulos/reportes/armado.py
# Equipo E5: Junta las consultas y los cálculos en UN diccionario por reporte.
from datetime import timedelta
from . import consultas_reportes as q
from .calculos import DIAS, ESTATUS, LETRA, PRESENTES, en_riesgo, porcentaje_asistencia, totales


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


DIAS_COMPLETOS = ("lunes", "martes", "miércoles", "jueves", "viernes", "sábado", "domingo")
INCIDENCIAS = ("Retardo", "Salida anticipada", "Falta", "Falta justificada")   # se listan con nombre, en este orden


def _pct(presentes, esperados):
    return round(presentes / esperados * 100, 1) if esperados else None


def reporte_cierre(fecha, turno=None, grupo_ids=()):
    """Cierre del día: resumen por grupo, alumnos con incidencia y los que no tienen registro.
    turno None = ambos; grupo_ids vacío = todos los grupos del turno.
    El % es "vinieron / alumnos que tenían clase". Mientras no se cierre el turno,
    quien no ha pasado su credencial cuenta como "Sin registro", no como falta."""
    filas = q.alumnos_del_cierre(fecha, turno, grupo_ids)

    grupos = {}            # grupo_id -> resumen del grupo (en el orden de la consulta)
    incidencias, sin_registro = [], []
    for f in filas:
        g = grupos.setdefault(f["grupo_id"], {
            "grupo_id": f["grupo_id"], "grupo": f["grupo"], "carrera": f["carrera"], "turno": f["turno"],
            "esperados": 0, "Sin registro": 0, **{e: 0 for e in ESTATUS},
        })
        g["esperados"] += 1
        alumno = {
            "grupo": f["grupo"], "turno": f["turno"], "matricula": f["matricula"], "alumno_id": f["alumno_id"],
            "nombre_completo": f"{f['apellidos']} {f['nombre']}", "estatus": f["estatus"],
            "hora_entrada": f["hora_entrada"], "hora_salida": f["hora_salida"], "origen": f["origen"],
        }
        if f["estatus"] in ESTATUS:
            g[f["estatus"]] += 1
            if f["estatus"] in INCIDENCIAS:
                incidencias.append(alumno)
        else:
            g["Sin registro"] += 1
            sin_registro.append(alumno)

    lista_grupos = []
    for g in grupos.values():
        g["presentes"] = sum(g[e] for e in PRESENTES)
        g["porcentaje"] = _pct(g["presentes"], g["esperados"])
        lista_grupos.append(g)

    tot = {clave: sum(g[clave] for g in lista_grupos)
           for clave in ("esperados", "presentes", "Sin registro", *ESTATUS)}
    tot["porcentaje"] = _pct(tot["presentes"], tot["esperados"])

    orden = {e: i for i, e in enumerate(INCIDENCIAS)}
    incidencias.sort(key=lambda a: (orden[a["estatus"]], a["grupo"], a["nombre_completo"]))

    elegidos = q.grupos_por_id(grupo_ids)
    alcance = f"Turno {turno}" if turno else "Ambos turnos"
    if elegidos:
        alcance += " · Grupos " + ", ".join(elegidos)

    return {
        "fecha": fecha,
        "dia_nombre": DIAS_COMPLETOS[fecha.weekday()],
        "turno": turno,
        "grupo_ids": list(grupo_ids),
        "alcance": alcance,
        "grupos": lista_grupos,
        "totales": tot,
        "incidencias": incidencias,
        "sin_registro": sin_registro,
        "avisos": q.avisos_del_cierre(fecha, turno, grupo_ids),
    }


def nombre_archivo(prefijo, clave, desde, hasta, extension):
    return f"reporte_{prefijo}_{clave}_{desde.isoformat()}_{hasta.isoformat()}.{extension}"