# app/modulos/rfid_panel/routes.py  —  Equipo E3: Panel de credenciales, monitor y préstamos
# Este archivo es de E3. Solo E3 lo modifica. Todas las rutas: solo Administrador.
import pymysql
from flask import Blueprint, abort, flash, redirect, render_template, request, url_for
 
from app.comun.auth import rol_requerido
from app.comun.consultas import ESTATUS, INSIGNIA, grupos_con_carrera
from app.comun.tiempo import ahora   # hora de México (archivo de la maestra)
 
from . import consultas_credenciales as q
from .validaciones import limpiar_uid, validar_uid
 
bp = Blueprint("rfid_panel", __name__,
               template_folder="templates", static_folder="static",
               static_url_path="/static/rfid_panel")
 
ESTATUS_CREDENCIAL = ("Activa", "Extraviada", "Inactiva")
 
@bp.context_processor
def datos_para_plantillas():
    return {"INSIGNIA": INSIGNIA, "ESTATUS": ESTATUS}
 
# ---------------------------------------------------------------- Credenciales
@bp.route("/")
@rol_requerido("Administrador")
def index():
    texto = request.args.get("q", "").strip()
    grupo_id = request.args.get("grupo_id", type=int)
    estatus = request.args.get("estatus", "")
    if estatus not in ESTATUS_CREDENCIAL:
        estatus = ""
    return render_template(
        "rfid_panel/index.html",
        credenciales=q.listar_credenciales(texto, grupo_id, estatus),
        ind=q.indicadores(), grupos=grupos_con_carrera(),
        texto=texto, grupo_id=grupo_id, estatus=estatus, opciones_estatus=ESTATUS_CREDENCIAL,
    )
 
@bp.route("/nueva", methods=["GET", "POST"])
@rol_requerido("Administrador")
def nueva():
    datos, errores = {}, {}
    if request.method == "POST":
        datos = {"alumno_id": request.form.get("alumno_id", type=int),
                 "uid": limpiar_uid(request.form.get("uid"))}
        if datos["alumno_id"] not in {a["alumno_id"] for a in q.alumnos_sin_credencial()}:
            errores["alumno_id"] = "Seleccione un alumno que todavía no tenga credencial."
        error_uid = validar_uid(datos["uid"])
        if error_uid:
            errores["uid"] = error_uid
        if not errores:
            q.crear_credencial(datos["alumno_id"], datos["uid"], ahora().date())
            flash(f"Credencial {datos['uid']} registrada. Ya se puede pasar por el lector.", "exito")
            return redirect(url_for("rfid_panel.index"))
        flash("Revise los campos marcados.", "error")
    return render_template("rfid_panel/formulario.html", modo="nueva", datos=datos, errores=errores,
                           alumnos=q.alumnos_sin_credencial()), (400 if errores else 200)
 
@bp.route("/<int:credencial_id>/reponer", methods=["GET", "POST"])
@rol_requerido("Administrador")
def reponer(credencial_id):
    credencial = q.credencial_por_id(credencial_id) or abort(404)
    datos, errores = {}, {}
    if request.method == "POST":
        datos = {"uid": limpiar_uid(request.form.get("uid"))}
        error_uid = validar_uid(datos["uid"], excepto_credencial_id=credencial_id)
        if not error_uid and datos["uid"] == credencial["uid_rfid"]:
            error_uid = "Es la misma tarjeta. Pase la tarjeta NUEVA por el lector."
        if error_uid:
            errores["uid"] = error_uid
            flash("Revise los campos marcados.", "error")
        else:
            q.reponer_credencial(credencial_id, datos["uid"], ahora().date())
            flash(f"Credencial de {credencial['alumno']} repuesta. La tarjeta anterior ya no sirve.", "exito")
            return redirect(url_for("rfid_panel.index"))
    return render_template("rfid_panel/formulario.html", modo="reponer", credencial=credencial,
                           datos=datos, errores=errores), (400 if errores else 200)
 
@bp.route("/<int:credencial_id>/estatus", methods=["POST"])
@rol_requerido("Administrador")
def cambiar_estatus(credencial_id):
    credencial = q.credencial_por_id(credencial_id) or abort(404)
    estatus = request.form.get("estatus")
    if estatus not in ESTATUS_CREDENCIAL:
        abort(400)
    q.cambiar_estatus(credencial_id, estatus)
    flash(f"Credencial de {credencial['alumno']}: {estatus}.", "exito")
    return redirect(request.referrer or url_for("rfid_panel.index"))
 
# ---------------------------------------------------------------- Monitor (PI-06)
@bp.route("/monitor")
@rol_requerido("Administrador")
def monitor():
    return render_template("rfid_panel/monitor.html", resumen=q.resumen_de_hoy(ahora().date()), hoy=ahora())
 
@bp.route("/monitor/resumen")
@rol_requerido("Administrador")
def monitor_resumen():
    """JSON con el conteo del día; el monitor lo vuelve a pedir cada pocos segundos."""
    return {"resumen": q.resumen_de_hoy(ahora().date())}
 
# ---------------------------------------------------------------- Tarjetas de préstamo (PI-11, PI-12)
def _pintar_prestamo(datos, errores):
    """Pinta la Pantalla 6. La usan prestamo() y prestamo_nueva() cuando el alta del lote trae errores."""
    hoy = ahora()
    return render_template("rfid_panel/prestamo.html", hoy=hoy, tarjetas=q.tarjetas_prestamo(hoy.date()),
                           alumnos=q.alumnos_activos(), datos=datos, errores=errores), (400 if errores else 200)

@bp.route("/prestamo")
@rol_requerido("Administrador")
def prestamo():
    return _pintar_prestamo({}, {})
 
@bp.route("/prestamo/prestar", methods=["POST"])
@rol_requerido("Administrador")
def prestamo_prestar():
    hoy = ahora().date()
    alumno_id = request.form.get("alumno_id", type=int)
    prestamo_id = request.form.get("prestamo_id", type=int)
    if alumno_id not in {a["alumno_id"] for a in q.alumnos_activos()} or not prestamo_id:
        flash("Seleccione el alumno y una tarjeta libre.", "error")
    else:
        try:
            prestada = q.prestar(prestamo_id, alumno_id, hoy)
        except pymysql.err.IntegrityError:          # UNIQUE (alumno_id, fecha_prestamo)
            flash("Ese alumno ya tiene una tarjeta de préstamo hoy.", "error")
        else:
            if prestada:
                flash("Tarjeta prestada. Sirve solo hoy: pídale que la devuelva al salir.", "exito")
            else:
                flash("Esa tarjeta ya está prestada hoy. Elija otra.", "error")
    return redirect(url_for("rfid_panel.prestamo"))
 
@bp.route("/prestamo/<int:prestamo_id>/devolver", methods=["POST"])
@rol_requerido("Administrador")
def prestamo_devolver(prestamo_id):
    q.devolver(prestamo_id)
    flash("Tarjeta devuelta: ya está libre.", "exito")
    return redirect(url_for("rfid_panel.prestamo"))
 
@bp.route("/prestamo/<int:prestamo_id>/baja", methods=["POST"])
@rol_requerido("Administrador")
def prestamo_baja(prestamo_id):
    q.baja_prestamo(prestamo_id)
    flash("Tarjeta dada de baja. El lector ya no la acepta.", "exito")
    return redirect(url_for("rfid_panel.prestamo"))
 
@bp.route("/prestamo/nueva", methods=["POST"])
@rol_requerido("Administrador")
def prestamo_nueva():
    datos = {"etiqueta": request.form.get("etiqueta", "").strip().upper(),
             "uid": limpiar_uid(request.form.get("uid"))}
    errores = {}
    if not datos["etiqueta"] or len(datos["etiqueta"]) > 10:
        errores["etiqueta"] = "Escriba la etiqueta de la tarjeta (máximo 10 caracteres), por ejemplo P-04."
    error_uid = validar_uid(datos["uid"])
    if error_uid:
        errores["uid"] = error_uid
    if errores:
        flash("Revise los campos marcados.", "error")
        return _pintar_prestamo(datos, errores)
    try:
        q.crear_tarjeta_prestamo(datos["etiqueta"], datos["uid"])
    except pymysql.err.IntegrityError:              # etiqueta o UID repetidos
        flash("Ya existe una tarjeta con esa etiqueta o ese UID.", "error")
        return _pintar_prestamo(datos, {"etiqueta": "Revise que la etiqueta no esté repetida."})
    flash(f"Tarjeta {datos['etiqueta']} agregada al lote.", "exito")
    return redirect(url_for("rfid_panel.prestamo"))
