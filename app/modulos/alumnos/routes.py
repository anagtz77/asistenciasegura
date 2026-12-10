# app/modulos/alumnos/routes.py  —  Módulo de la maestra: Alumnos (padrón del plantel)
# Lista, alta, edición, baja/reactivación e importación desde Excel. Todas las rutas: solo Administrador.
import pymysql
from flask import Blueprint, abort, flash, redirect, render_template, request, send_file, url_for

from app.comun.auth import rol_requerido
from app.comun.consultas import grupos_con_carrera

from . import consultas_alumnos as q
from .importar import ArchivoInvalido, leer_archivo, plantilla_xlsx, revisar
from .validaciones import limpiar_datos, telefono_para_mostrar, validar_datos

bp = Blueprint("alumnos", __name__,
               template_folder="templates", static_folder="static",
               static_url_path="/static/alumnos")

ESTADOS = ("Activo", "Baja")


# ---------------------------------------------------------------- Lista
@bp.route("/")
@rol_requerido("Administrador")
def index():
    texto = request.args.get("q", "").strip()
    grupo_id = request.args.get("grupo_id", type=int)
    estado = request.args.get("estado", "Activo")       # por omisión se ven solo los activos
    if estado not in ESTADOS:
        estado = ""                                      # "Todos"
    return render_template(
        "alumnos/index.html",
        alumnos=q.listar_alumnos(texto, grupo_id, estado), ind=q.indicadores(),
        grupos=grupos_con_carrera(), texto=texto, grupo_id=grupo_id, estado=estado, estados=ESTADOS,
        telefono=telefono_para_mostrar,
    )


# ---------------------------------------------------------------- Alta y edición
def _revisar_formulario(excepto_alumno_id=None):
    """Lee el formulario y lo revisa. Regresa (datos, errores). La usan nuevo() y editar()."""
    datos = limpiar_datos(request.form)
    datos["grupo_id"] = request.form.get("grupo_id", type=int)
    errores = validar_datos(datos)
    if not datos["grupo_id"] or not q.grupo_existe(datos["grupo_id"]):
        errores["grupo_id"] = "Seleccione el grupo."
    if "matricula" not in errores:
        quien = q.matricula_en_uso(datos["matricula"], excepto_alumno_id)
        if quien:
            errores["matricula"] = f"Ese número de control ya lo tiene {quien}."
    if "curp" not in errores:
        quien = q.curp_en_uso(datos["curp"], excepto_alumno_id)
        if quien:
            errores["curp"] = f"Esa CURP ya la tiene {quien}."
    return datos, errores


def _pintar_formulario(modo, datos, errores, alumno=None):
    return render_template("alumnos/formulario.html", modo=modo, datos=datos, errores=errores,
                           alumno=alumno, grupos=grupos_con_carrera()), (400 if errores else 200)


@bp.route("/nuevo", methods=["GET", "POST"])
@rol_requerido("Administrador")
def nuevo():
    if request.method == "GET":
        return _pintar_formulario("nuevo", {}, {})
    datos, errores = _revisar_formulario()
    if not errores:
        try:
            q.crear_alumno(datos, datos["grupo_id"])
        except pymysql.err.IntegrityError:          # alguien guardó el mismo No. de control/CURP al mismo tiempo
            errores["matricula"] = "El número de control o la CURP ya están registrados."
        else:
            flash(f"{datos['nombre']} {datos['apellidos']} quedó registrado. "
                  "Ahora puede darle de alta su credencial.", "exito")
            return redirect(url_for("alumnos.index"))
    flash("Revise los campos marcados.", "error")
    return _pintar_formulario("nuevo", datos, errores)


@bp.route("/<int:alumno_id>/editar", methods=["GET", "POST"])
@rol_requerido("Administrador")
def editar(alumno_id):
    alumno = q.alumno_por_id(alumno_id) or abort(404)
    if request.method == "GET":
        datos = {**alumno, "tutor_nombre": alumno["tutor_nombre"] or "",
                 "tutor_telefono": telefono_para_mostrar(alumno["telefono_whatsapp"] or "")}
        return _pintar_formulario("editar", datos, {}, alumno)
    datos, errores = _revisar_formulario(excepto_alumno_id=alumno_id)
    if not errores:
        try:
            q.actualizar_alumno(alumno_id, datos, datos["grupo_id"])
        except pymysql.err.IntegrityError:
            errores["matricula"] = "El número de control o la CURP ya están registrados."
        else:
            flash(f"Datos de {datos['nombre']} {datos['apellidos']} actualizados.", "exito")
            return redirect(url_for("alumnos.index"))
    flash("Revise los campos marcados.", "error")
    return _pintar_formulario("editar", datos, errores, alumno)


@bp.route("/<int:alumno_id>/estado", methods=["POST"])
@rol_requerido("Administrador")
def cambiar_estado(alumno_id):
    alumno = q.alumno_por_id(alumno_id) or abort(404)
    estado = request.form.get("estado")
    if estado not in ESTADOS:
        abort(400)
    q.cambiar_estado(alumno_id, estado)
    if estado == "Baja":
        flash(f"{alumno['nombre_completo']} quedó dado de baja. Su credencial ya no abre el carril.", "exito")
    else:
        flash(f"{alumno['nombre_completo']} está activo otra vez.", "exito")
    return redirect(request.referrer or url_for("alumnos.index"))


# ---------------------------------------------------------------- Importar desde Excel
@bp.route("/importar", methods=["GET", "POST"])
@rol_requerido("Administrador")
def importar():
    """Todo o nada: si UN renglón trae error, no se guarda ninguno y se listan los errores.
    Así Control Escolar corrige el Excel y lo vuelve a subir completo, sin duplicar a nadie."""
    if request.method == "GET":
        return render_template("alumnos/importar.html", errores=[], total=0)
    try:
        filas = leer_archivo(request.files.get("archivo"))
    except ArchivoInvalido as error:
        flash(str(error), "error")
        return render_template("alumnos/importar.html", errores=[], total=0), 400

    listos, errores = revisar(filas)
    if errores:
        flash(f"No se importó ningún alumno: {len(errores)} de {len(filas)} renglones tienen errores. "
              "Corríjalos en el Excel y vuelva a subirlo.", "error")
        return render_template("alumnos/importar.html", errores=errores, total=len(filas)), 400
    try:
        cuantos = q.importar_alumnos(listos)
    except pymysql.err.IntegrityError:
        flash("No se importó ningún alumno: un número de control o una CURP ya estaba registrado. "
              "Vuelva a subir el archivo para ver cuál.", "error")
        return render_template("alumnos/importar.html", errores=[], total=0), 400
    flash(f"Se importaron {cuantos} alumnos. El siguiente paso es darles de alta su credencial.", "exito")
    return redirect(url_for("alumnos.index"))


@bp.route("/importar/plantilla.xlsx")
@rol_requerido("Administrador")
def plantilla():
    claves = sorted({g["clave"] for g in grupos_con_carrera()})
    return send_file(plantilla_xlsx(claves), as_attachment=True,
                     download_name="plantilla_alumnos.xlsx",
                     mimetype="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
