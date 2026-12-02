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

bp = Blueprint(
    "alertas",
    __name__,
    template_folder="templates",
    static_folder="static",
    static_url_path="/static/alertas",
)

ESTATUS_ENVIO = ("Enviado", "Fallido", "Pendiente")
PATRON_TELEFONO = re.compile(r"^52\d{10,11}$")  # 52 + 10 dígitos (con o sin el 1 de celular)


def enmascarar(telefono):
    """'5215550000111' -> '52•••••••0111'. Los teléfonos de los tutores no se muestran completos."""
    if not telefono:
        return "Sin teléfono"
    return telefono[:2] + "•" * (len(telefono) - 6) + telefono[-4:]


@bp.context_processor
def datos_para_plantillas():
    return {"INSIGNIA": INSIGNIA, "enmascarar": enmascarar}


@bp.route("/")
@rol_requerido("Administrador", "Orientadora")
def index():
    return render_template("alertas/index.html")

