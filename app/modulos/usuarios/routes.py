# app/modulos/usuarios/routes.py  —  Usuarios y roles (lo programa el otro grupo)
# Este archivo es del otro grupo. Los equipos E1 a E5 no lo modifican.
from flask import Blueprint, render_template
 
from app.comun.auth import rol_requerido
 
bp = Blueprint("usuarios", __name__,
               template_folder="templates", static_folder="static",
               static_url_path="/static/usuarios")
 
 
@bp.route("/")
@rol_requerido("Administrador")
def index():
    return render_template("usuarios/index.html")
