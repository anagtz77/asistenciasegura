# app/modulos/alertas/routes.py  —  Equipo E4: Alertas de WhatsApp
# Este archivo es de E4. Solo E4 lo modifica.
import re
from datetime import date
 
from flask import Blueprint, current_app, flash, redirect, render_template, request, url_for
 
from app.comun.auth import rol_requerido
from app.comun.consultas import INSIGNIA
from app.comun.tiempo import ahora
 
from . import consultas_alertas as q
from . import servicio
from .mensajes import INCIDENCIAS, PLANTILLAS, armar_mensaje
<<<<<<< HEAD

bp = Blueprint("alertas", __name__,
               template_folder="templates", static_folder="static",
               static_url_path="/static/alertas")

ESTATUS_ENVIO = ("Enviado", "Fallido", "Pendiente")
PATRON_TELEFONO = re.compile(r"^52\d{10,11}$")   # 52 + 10 dígitos (con o sin el 1 de celular)

=======
 
bp = Blueprint("alertas", __name__,
               template_folder="templates", static_folder="static",
               static_url_path="/static/alertas")
 
ESTATUS_ENVIO = ("Enviado", "Fallido", "Pendiente")
PATRON_TELEFONO = re.compile(r"^52\d{10,11}$")   # 52 + 10 dígitos (con o sin el 1 de celular)
 
>>>>>>> main
def enmascarar(telefono):
    """'5215550000111' -> '52•••••••0111'. Los teléfonos de los tutores no se muestran completos."""
    if not telefono:
        return "Sin teléfono"
    return telefono[:2] + "•" * (len(telefono) - 6) + telefono[-4:]
<<<<<<< HEAD

@bp.context_processor
def datos_para_plantillas():
    return {"INSIGNIA": INSIGNIA, "enmascarar": enmascarar}

=======
 
@bp.context_processor
def datos_para_plantillas():
    return {"INSIGNIA": INSIGNIA, "enmascarar": enmascarar}
 
>>>>>>> main
# ---------------------------------------------------------------- PI-13 historial
@bp.route("/")
@rol_requerido("Administrador", "Orientadora")
def index():
    texto_fecha = request.args.get("fecha", ahora().date().isoformat())
    try:
        fecha = date.fromisoformat(texto_fecha) if texto_fecha else None
    except ValueError:
        flash("La fecha no es válida; se muestran todas.", "aviso")
        fecha = None
    tipo = request.args.get("tipo", "")
    estatus = request.args.get("estatus", "")
    texto = request.args.get("q", "").strip()
    tipo = tipo if tipo in INCIDENCIAS else ""
    estatus = estatus if estatus in ESTATUS_ENVIO else ""
    return render_template(
        "alertas/index.html",
        avisos=q.listar_avisos(fecha, tipo, estatus, texto),
        ind=q.indicadores(fecha or ahora().date()), fecha=fecha, tipo=tipo, estatus=estatus, texto=texto,
        tipos=INCIDENCIAS, estatus_envio=ESTATUS_ENVIO, modo=current_app.config.get("WHATSAPP_MODO", "simulado"),
    )
<<<<<<< HEAD

=======
 
>>>>>>> main
@bp.route("/<int:notificacion_id>/reenviar", methods=["POST"])
@rol_requerido("Administrador", "Orientadora")
def reenviar(notificacion_id):
    ok, detalle = servicio.reenviar(notificacion_id)
    if ok:
        flash("Aviso reenviado.", "exito")
    else:
        flash(f"No se pudo reenviar: {detalle}", "error")
    return redirect(request.referrer or url_for("alertas.index"))
<<<<<<< HEAD

=======
 
>>>>>>> main
# ---------------------------------------------------------------- Mensajes y prueba de envío
@bp.route("/prueba", methods=["GET", "POST"])
@rol_requerido("Administrador")
def prueba():
    telefono, tipo, error = "", "Retardo", None
    if request.method == "POST":
        telefono = re.sub(r"\D", "", request.form.get("telefono", ""))
        tipo = request.form.get("tipo", "Retardo")
        if not PATRON_TELEFONO.match(telefono):
            error = "Escriba el número con lada de país, sin espacios: 52 + 10 dígitos."
        elif tipo not in INCIDENCIAS:
            error = "Seleccione un tipo de aviso."
        else:
            ok, detalle = servicio.enviar_prueba(telefono, tipo)
            if ok:
                flash(f"Mensaje de prueba enviado ({detalle}).", "exito")
            else:
                flash(f"Meta rechazó el mensaje: {detalle}", "error")
            return redirect(url_for("alertas.prueba"))
        flash("Revise los campos marcados.", "error")
    hoy = ahora()
    ejemplos = {t: armar_mensaje(t, "Ana Sofía Martínez López", hoy.date(), "07:15") for t in PLANTILLAS}
    return render_template("alertas/prueba.html", ejemplos=ejemplos, telefono=telefono, tipo=tipo, error=error,
                           tipos=INCIDENCIAS, modo=current_app.config.get("WHATSAPP_MODO", "simulado"),
<<<<<<< HEAD
                           plantilla=current_app.config.get("WHATSAPP_PLANTILLA")), (400 if error else 200)
=======
                           plantilla=current_app.config.get("WHATSAPP_PLANTILLA")), (400 if error else 200)
>>>>>>> main
