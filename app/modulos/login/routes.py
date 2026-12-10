# app/modulos/login/routes.py  —  Equipo E1: Inicio de sesión + paneles por rol
# Este archivo es de E1. Solo E1 lo modifica.
# Integrado por la maestra a partir del trabajo del grupo 503 (repositorio asistenciasegura_new),
# adaptado al esquema, a los contratos y a la Guía de estilos de este repositorio.
#
# CONTRATO: al iniciar sesión, E1 debe guardar
#   session["usuario_id"], session["rol"], session["nombre"]   (ver app/comun/auth.py)
from datetime import date

from flask import (Blueprint, abort, flash, redirect, render_template, request,
                   session, url_for)
from werkzeug.security import check_password_hash

from app.comun.auth import login_requerido, rol_requerido
from app.comun.consultas import ESTATUS, INSIGNIA
from app.comun.tiempo import ahora

from . import consultas_login as q
from . import intentos

bp = Blueprint("login", __name__,
               template_folder="templates", static_folder="static",
               static_url_path="/static/login")

PRESENTES = ("Puntual", "Retardo", "Salida anticipada")


@bp.context_processor
def datos_para_plantillas():
    """INSIGNIA, ESTATUS y hhmm() quedan disponibles en las plantillas de E1 (solo las de este blueprint)."""
    return {"INSIGNIA": INSIGNIA, "ESTATUS": ESTATUS, "hhmm": hhmm}


def hhmm(hora):
    """MySQL regresa las columnas TIME como timedelta. Esto las muestra como 07:04."""
    if hora is None:
        return "—"
    minutos = int(hora.total_seconds()) // 60
    return f"{minutos // 60:02d}:{minutos % 60:02d}"


# ---------------------------------------------------------------- RF-LOG-01 a 04
@bp.route("/login", methods=["GET", "POST"])
def entrar():
    if "usuario_id" in session:
        return redirect(url_for("login.panel"))
    if request.method == "GET":
        return render_template("login/entrar.html", correo="")

    correo = (request.form.get("correo") or "").strip().lower()
    contrasena = request.form.get("contrasena") or ""

    def de_nuevo(mensaje, categoria, codigo):
        flash(mensaje, categoria)
        return render_template("login/entrar.html", correo=correo), codigo

    if not correo or not contrasena:
        return de_nuevo("Escriba su correo y su contraseña.", "error", 400)

    minutos = intentos.minutos_de_bloqueo(correo)
    if minutos:
        return de_nuevo(f"Cuenta bloqueada por varios intentos fallidos. Intente de nuevo en {minutos} min.",
                        "error", 429)

    usuario = q.usuario_por_correo(correo)
    if not usuario or not check_password_hash(usuario["contrasena_hash"], contrasena):
        quedan = intentos.registrar_fallo(correo)
        if quedan == 0:
            return de_nuevo(f"Correo o contraseña incorrectos. La cuenta quedó bloqueada "
                            f"{intentos.MINUTOS_BLOQUEO} min.", "error", 401)
        # El mismo mensaje exista o no el correo: así no se revela qué correos están registrados
        return de_nuevo(f"Correo o contraseña incorrectos. Le quedan {quedan} intento(s).", "error", 401)

    if not usuario["activo"]:
        return de_nuevo("Su cuenta está desactivada. Acuda a Control Escolar.", "error", 403)

    intentos.limpiar(correo)
    session.clear()
    session["usuario_id"] = usuario["usuario_id"]
    session["rol"] = usuario["rol"]
    session["nombre"] = usuario["nombre"]
    if usuario["rol"] == "Alumno":
        session["alumno_id"] = usuario["alumno_id"]
    return redirect(url_for("login.panel"))


@bp.route("/logout")
def salir():
    session.clear()
    flash("Sesión cerrada.", "info")
    return redirect(url_for("login.entrar"))


# ---------------------------------------------------------------- RF-LOG-05
@bp.route("/panel")
@login_requerido
def panel():
    """Un solo punto de entrada: cada rol se va a su pantalla."""
    rol = session.get("rol")
    if rol == "Alumno":
        return redirect(url_for("login.mi_asistencia"))
    if rol == "Padre de familia":
        return redirect(url_for("login.mis_hijos"))

    fecha = ahora().date()
    texto = request.args.get("fecha")
    if texto:
        try:
            fecha = date.fromisoformat(texto)
        except ValueError:
            flash("La fecha no es válida. Se muestra la de hoy.", "aviso")

    resumen = q.resumen_del_dia(fecha)
    return render_template(
        "login/panel.html",
        fecha=fecha,
        resumen=resumen,
        presentes=sum(resumen.get(e, 0) for e in PRESENTES),
        avisos=q.avisos_del_dia(fecha),
        registros=q.ultimos_registros(fecha),
    )


def _historial(alumno_id):
    """Lo que necesita el fragmento _historial.html. None si el alumno no existe."""
    alumno = q.datos_alumno(alumno_id) if alumno_id else None
    if not alumno:
        return None
    return {"alumno": alumno, "conteo": q.conteo_alumno(alumno_id), "historial": q.historial_alumno(alumno_id)}


# ---------------------------------------------------------------- RF-LOG-06 (alumno)
@bp.route("/mi-asistencia")
@rol_requerido("Alumno")
def mi_asistencia():
    datos = _historial(session.get("alumno_id")) or {"alumno": None}
    return render_template("login/mi_asistencia.html", **datos)


# ---------------------------------------------------------------- RF-LOG-07 (padre)
@bp.route("/mis-hijos")
@rol_requerido("Padre de familia")
def mis_hijos():
    hijos = q.hijos_del_padre(session["usuario_id"])
    if len(hijos) == 1:
        return redirect(url_for("login.historial_hijo", alumno_id=hijos[0]["alumno_id"]))
    return render_template("login/mis_hijos.html", hijos=hijos)


@bp.route("/mis-hijos/<int:alumno_id>")
@rol_requerido("Padre de familia")
def historial_hijo(alumno_id):
    # PI-03: un padre NUNCA ve a un alumno que no es su hijo, aunque cambie el número en la URL
    if not q.es_hijo_del_padre(session["usuario_id"], alumno_id):
        abort(403)
    datos = _historial(alumno_id) or abort(404)
    return render_template("login/historial_hijo.html", **datos,
                           avisos=q.avisos_del_alumno(alumno_id),
                           varios_hijos=len(q.hijos_del_padre(session["usuario_id"])) > 1)
