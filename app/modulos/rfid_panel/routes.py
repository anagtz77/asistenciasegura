
# app/modulos/rfid_panel/routes.py
# Equipo 3 - AsistenciaSegura-CECyTEM
# Panel de credenciales, monitor y tarjetas de préstamo.

from flask import (
    Blueprint, abort, flash, redirect,
    render_template, request, url_for, jsonify
)

from app.comun.auth import rol_requerido
from app.comun.consultas import ESTATUS, INSIGNIA, grupos_con_carrera
from app.comun.tiempo import ahora

from . import consultas_credenciales as q
from .validaciones import (
    limpiar_uid,
    validar_uid,
    validar_etiqueta
)


bp = Blueprint(
    "rfid_panel",
    __name__,
    template_folder="templates",
    static_folder="static",
    static_url_path="/static/rfid_panel"
)

ESTATUS_CREDENCIAL = ("Activa", "Extraviada", "Inactiva")


@bp.context_processor
def datos_para_plantillas():
    return {
        "INSIGNIA": INSIGNIA,
        "ESTATUS": ESTATUS
    }


# ==========================================================
# FUNCIONES AUXILIARES
# ==========================================================

def misma_fecha(valor, fecha):
    """Compara fechas aunque MySQL devuelva date o texto."""

    if valor is None:
        return False

    return str(valor)[:10] == fecha.isoformat()


# ==========================================================
# CREDENCIALES
# ==========================================================

@bp.route("/")
@rol_requerido("Administrador")
def index():

    texto = request.args.get("buscar", "").strip()
    grupo_id = request.args.get("grupo_id")
    estatus = request.args.get("estatus", "")

    credenciales = q.listar_credenciales(
        texto=texto,
        grupo_id=grupo_id,
        estatus=estatus
    )

    datos = q.indicadores()
    grupos = grupos_con_carrera()

    fecha = ahora().date()

    alumnos_sin_credencial = q.alumnos_sin_credencial()
    tarjetas = q.tarjetas_prestamo(fecha)

    prestamos_hoy = sum(
        1 for tarjeta in tarjetas
        if int(tarjeta.get("activa") or 0) == 1
        and misma_fecha(tarjeta.get("fecha_prestamo"), fecha)
    )

    return render_template(
        "rfid_panel/index.html",
        credenciales=credenciales,
        indicadores=datos,
        grupos=grupos,
        buscar=texto,
        grupo_id=grupo_id,
        estatus=estatus,
        alumnos_sin_credencial=len(alumnos_sin_credencial),
        prestamos_hoy=prestamos_hoy
    )


# ==========================================================
# DAR DE ALTA CREDENCIAL
# ==========================================================

@bp.route("/nueva", methods=["GET", "POST"])
@rol_requerido("Administrador")
def nueva():

    alumnos = q.alumnos_sin_credencial()

    if request.method == "POST":

        alumno_id = request.form.get("alumno_id")
        uid = request.form.get("uid", "")

        try:
            if not alumno_id:
                raise ValueError("Selecciona un alumno.")

            uid = validar_uid(uid)

            q.crear_credencial(
                alumno_id,
                uid,
                ahora().date()
            )

            flash("Credencial registrada correctamente.", "exito")
            return redirect(url_for("rfid_panel.index"))

        except ValueError as error:
            flash(str(error), "error")
            return redirect(url_for("rfid_panel.nueva"))

    return render_template(
        "rfid_panel/formulario.html",
        alumno=None,
        alumnos=alumnos,
        credencial=None,
        modo="nueva"
    )


# ==========================================================
# REPONER CREDENCIAL
# ==========================================================

@bp.route("/<int:credencial_id>/reponer", methods=["GET", "POST"])
@rol_requerido("Administrador")
def reponer(credencial_id):

    credencial = q.credencial_por_id(credencial_id)

    if not credencial:
        abort(404)

    if request.method == "POST":

        uid = request.form.get("uid", "")

        try:
            uid = validar_uid(
                uid,
                excepto=credencial_id
            )

            q.reponer_credencial(
                credencial_id,
                uid,
                ahora().date()
            )

            flash("Credencial repuesta correctamente.", "exito")
            return redirect(url_for("rfid_panel.index"))

        except ValueError as error:
            flash(str(error), "error")
            return redirect(
                url_for("rfid_panel.reponer", credencial_id=credencial_id)
            )

    return render_template(
        "rfid_panel/formulario.html",
        alumno=credencial,
        alumnos=[],
        credencial=credencial,
        modo="reponer"
    )


# ==========================================================
# CAMBIAR ESTATUS
# ==========================================================

@bp.route("/<int:credencial_id>/estatus", methods=["POST"])
@rol_requerido("Administrador")
def cambiar_estatus(credencial_id):

    estatus = request.form.get("estatus", "")

    if estatus not in ESTATUS_CREDENCIAL:
        abort(400)

    credencial = q.credencial_por_id(credencial_id)

    if not credencial:
        abort(404)

    q.cambiar_estatus(credencial_id, estatus)

    flash("Estatus actualizado correctamente.", "exito")

    return redirect(url_for("rfid_panel.index"))


# ==========================================================
# MONITOR DE CARRILES
# ==========================================================

@bp.route("/monitor")
@rol_requerido("Administrador")
def monitor():

    return render_template("rfid_panel/monitor.html")


@bp.route("/monitor/resumen")
@rol_requerido("Administrador")
def monitor_resumen():

    fecha = ahora().date()
    resumen = q.resumen_de_hoy(fecha)

    return jsonify(resumen or {})


# ==========================================================
# TARJETAS DE PRÉSTAMO
# ==========================================================

@bp.route("/prestamo")
@rol_requerido("Administrador")
def prestamo():

    fecha = ahora().date()

    tarjetas = q.tarjetas_prestamo(fecha)
    alumnos = q.alumnos_activos()

    return render_template(
        "rfid_panel/prestamo.html",
        tarjetas=tarjetas,
        alumnos=alumnos,
        fecha=fecha
    )


# ==========================================================
# REALIZAR PRÉSTAMO
# ==========================================================

@bp.route("/prestamo/prestar", methods=["POST"])
@rol_requerido("Administrador")
def prestamo_prestar():

    prestamo_id = request.form.get("prestamo_id")
    alumno_id = request.form.get("alumno_id")

    if not prestamo_id or not alumno_id:
        flash("Selecciona un alumno y una tarjeta.", "error")
        return redirect(url_for("rfid_panel.prestamo"))

    fecha = ahora().date()

    try:

        tarjetas = q.tarjetas_prestamo(fecha)

        for tarjeta in tarjetas:

            if (
                str(tarjeta.get("alumno_id")) == str(alumno_id)
                and misma_fecha(tarjeta.get("fecha_prestamo"), fecha)
                and int(tarjeta.get("activa") or 0) == 1
            ):
                flash("El alumno ya tiene un préstamo hoy.", "error")
                return redirect(url_for("rfid_panel.prestamo"))

        resultado = q.prestar(
            prestamo_id,
            alumno_id,
            fecha
        )

        if not resultado:
            flash(
                "La tarjeta ya está prestada o no está disponible.",
                "error"
            )
        else:
            flash("Préstamo realizado correctamente.", "exito")

    except ValueError as error:
        flash(str(error), "error")

    except Exception:
        flash("No fue posible realizar el préstamo.", "error")

    return redirect(url_for("rfid_panel.prestamo"))


# ==========================================================
# DEVOLVER TARJETA
# ==========================================================

@bp.route("/prestamo/<int:prestamo_id>/devolver", methods=["POST"])
@rol_requerido("Administrador")
def prestamo_devolver(prestamo_id):

    try:
        resultado = q.devolver(prestamo_id)

        if resultado:
            flash("Tarjeta devuelta correctamente.", "exito")
        else:
            flash("La tarjeta no existe o ya fue devuelta.", "error")

    except Exception:
        flash("No fue posible devolver la tarjeta.", "error")

    return redirect(url_for("rfid_panel.prestamo"))


# ==========================================================
# DAR DE BAJA TARJETA
# ==========================================================

@bp.route("/prestamo/<int:prestamo_id>/baja", methods=["POST"])
@rol_requerido("Administrador")
def prestamo_baja(prestamo_id):

    try:
        resultado = q.baja_prestamo(prestamo_id)

        if resultado:
            flash("Tarjeta dada de baja correctamente.", "exito")
        else:
            flash("No fue posible dar de baja la tarjeta.", "error")

    except ValueError as error:
        flash(str(error), "error")

    except Exception:
        flash("Ocurrió un error al dar de baja la tarjeta.", "error")

    return redirect(url_for("rfid_panel.prestamo"))


# ==========================================================
# REGISTRAR NUEVA TARJETA DE PRÉSTAMO
# ==========================================================

@bp.route("/prestamo/nueva", methods=["POST"])
@rol_requerido("Administrador")
def prestamo_nueva():

    etiqueta = request.form.get("etiqueta", "")
    uid = request.form.get("uid", "")

    try:

        etiqueta = validar_etiqueta(etiqueta)
        uid = validar_uid(uid)

        q.crear_tarjeta_prestamo(
            etiqueta,
            uid
        )

        flash(
            "Tarjeta de préstamo registrada correctamente.",
            "exito"
        )

    except ValueError as error:

        flash(str(error), "error")

    except Exception:

        flash("No fue posible registrar la tarjeta.", "error")

    return redirect(url_for("rfid_panel.prestamo"))
