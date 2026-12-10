# app/modulos/reportes/routes.py
# Equipo E5: Reportes por grupo e individual
from io import BytesIO
from flask import Blueprint, abort, flash, redirect, render_template, request, send_file, url_for
from app.comun.auth import rol_requerido
from app.comun.consultas import INSIGNIA, grupos_con_carrera
from . import consultas_reportes as q
from .armado import nombre_archivo, reporte_alumno, reporte_cierre, reporte_grupo
from app.comun.tiempo import ahora
from .calculos import ESTATUS, enmascarar, hhmm, texto_porcentaje
from .exportar import excel_alumno, excel_cierre, excel_grupo, pdf_alumno, pdf_cierre, pdf_grupo
from .filtros import TURNOS, filtros_cierre, rango_de_fechas

bp = Blueprint("reportes", __name__,
               template_folder="templates", static_folder="static",
               static_url_path="/static/reportes")

MIME = {
    "pdf": "application/pdf",
    "excel": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
}
EXTENSION = {"pdf": "pdf", "excel": "xlsx"}


@bp.context_processor
def datos_para_plantillas():
    return {
        "INSIGNIA": INSIGNIA,
        "ESTATUS": ESTATUS,
        "porcentaje": texto_porcentaje,
        "enmascarar": enmascarar,
        "hhmm": hhmm,
    }


def _descargar(contenido, formato, nombre):
    return send_file(BytesIO(contenido), mimetype=MIME[formato], as_attachment=True, download_name=nombre)


@bp.route("/")
@rol_requerido("Administrador", "Orientadora")
def index():
    desde, hasta, _ = rango_de_fechas({})
    return render_template(
        "reportes/index.html",
        grupos=grupos_con_carrera(),
        alumnos=q.alumnos_para_selector(),
        desde=desde.isoformat(),
        hasta=hasta.isoformat(),
        hoy=hasta.isoformat(),
        turnos=TURNOS,
    )


@bp.route("/grupo")
@rol_requerido("Administrador", "Orientadora")
def grupo():
    grupo_id = request.args.get("grupo_id", type=int)
    if not grupo_id:
        flash("Seleccione un grupo.", "error")
        return redirect(url_for("reportes.index"))

    desde, hasta, error = rango_de_fechas(request.args)
    if error:
        flash(error, "error")
        return redirect(url_for("reportes.index"))

    datos = reporte_grupo(grupo_id, desde, hasta)
    if not datos:
        abort(404)

    formato = (request.args.get("formato") or "").lower()
    if formato in MIME:
        clave = datos["grupo"]["nombre"].replace(" ", "_")
        nombre = nombre_archivo("grupo", clave, desde, hasta, EXTENSION[formato])
        contenido = pdf_grupo(datos) if formato == "pdf" else excel_grupo(datos)
        return _descargar(contenido, formato, nombre)

    return render_template("reportes/grupo.html", r=datos)


@bp.route("/alumno")
@rol_requerido("Administrador", "Orientadora")
def alumno():
    alumno_id = request.args.get("alumno_id", type=int)
    if not alumno_id:
        flash("Seleccione un alumno.", "error")
        return redirect(url_for("reportes.index"))

    desde, hasta, error = rango_de_fechas(request.args)
    if error:
        flash(error, "error")
        return redirect(url_for("reportes.index"))

    datos = reporte_alumno(alumno_id, desde, hasta)
    if not datos:
        abort(404)

    formato = (request.args.get("formato") or "").lower()
    if formato in MIME:
        clave = datos["alumno"]["matricula"]
        nombre = nombre_archivo("alumno", clave, desde, hasta, EXTENSION[formato])
        contenido = pdf_alumno(datos) if formato == "pdf" else excel_alumno(datos)
        return _descargar(contenido, formato, nombre)

    return render_template("reportes/alumno.html", r=datos)


@bp.route("/cierre")
@rol_requerido("Administrador", "Orientadora")
def cierre():
    """Cierre del día por turno y, si se eligen, solo de algunos grupos."""
    fecha, turno, grupo_ids, error = filtros_cierre(request.args)
    if error:
        flash(error, "error")
        return redirect(url_for("reportes.index"))

    datos = reporte_cierre(fecha, turno, grupo_ids)

    formato = (request.args.get("formato") or "").lower()
    if formato in MIME:
        clave = (turno or "ambos-turnos").lower()
        nombre = f"cierre_{clave}_{fecha.isoformat()}.{EXTENSION[formato]}"
        contenido = pdf_cierre(datos) if formato == "pdf" else excel_cierre(datos)
        return _descargar(contenido, formato, nombre)

    es_hoy = fecha == ahora().date()
    return render_template("reportes/cierre.html", r=datos, es_hoy=es_hoy)

