# app/modulos/usuarios/routes.py  —  Equipo E6: Usuarios y roles
# Este archivo es de E6. Solo E6 lo modifica.
# Integrado por la maestra a partir del trabajo del grupo 503 (repositorio asistenciasegura_new),
# adaptado al esquema, a los contratos y a la Guía de estilos de este repositorio.
# Todas las rutas son SOLO para el rol Administrador (PI-04).
import secrets

import pymysql
from flask import Blueprint, abort, flash, redirect, render_template, request, session, url_for

from app.comun.auth import ROLES, rol_requerido

from . import consultas_usuarios as q
from .permisos import matriz_para_tabla
from .validaciones import validar_usuario

bp = Blueprint("usuarios", __name__,
               template_folder="templates", static_folder="static",
               static_url_path="/static/usuarios")

ESTADOS = (("activos", "Activas"), ("inactivos", "Desactivadas"), ("todos", "Todas"))


def _catalogos(usuario_id=None):
    """Lo que necesita el formulario para llenar sus listas."""
    return {
        "roles": q.roles(),
        "alumnos": q.alumnos_sin_cuenta(incluir_de_usuario=usuario_id),
        "tutores": q.tutores_sin_cuenta(incluir_de_usuario=usuario_id),
    }


def _formulario(modo, datos, errores, usuario_id=None):
    return render_template("usuarios/formulario.html", modo=modo, datos=datos, errores=errores,
                           usuario_id=usuario_id, **_catalogos(usuario_id)), (400 if errores else 200)


# ---------------------------------------------------------------- RF-ROL-01
@bp.route("/")
@rol_requerido("Administrador")
def index():
    texto = request.args.get("q", "").strip()
    rol_id = request.args.get("rol_id", type=int)
    estado = request.args.get("estado", "activos")
    if estado not in dict(ESTADOS):
        estado = "activos"
    return render_template("usuarios/index.html", usuarios=q.listar_usuarios(texto, rol_id, estado),
                           roles=q.roles(), estados=ESTADOS, texto=texto, rol_id=rol_id, estado=estado)


# ---------------------------------------------------------------- RF-ROL-02
@bp.route("/nuevo", methods=["GET", "POST"])
@rol_requerido("Administrador")
def nuevo():
    if request.method == "GET":
        return _formulario("nuevo", {}, {})
    datos, errores = validar_usuario(request.form)
    if not errores:
        try:
            q.crear_usuario(datos)
        except pymysql.err.IntegrityError:       # alguien registró el mismo correo al mismo tiempo
            errores["correo"] = "Ese correo ya tiene una cuenta."
        else:
            flash(f"Cuenta de {datos['nombre']} creada. Entregue la contraseña temporal en persona.", "exito")
            return redirect(url_for("usuarios.index"))
    flash("Revise los campos marcados.", "error")
    datos.pop("contrasena", None)                # la contraseña nunca se vuelve a mostrar
    return _formulario("nuevo", datos, errores)


# ---------------------------------------------------------------- RF-ROL-03
@bp.route("/<int:usuario_id>/editar", methods=["GET", "POST"])
@rol_requerido("Administrador")
def editar(usuario_id):
    usuario = q.usuario_por_id(usuario_id) or abort(404)
    if request.method == "GET":
        return _formulario("editar", usuario, {}, usuario_id)

    datos, errores = validar_usuario(request.form, usuario_id)
    if usuario["rol"] == "Administrador" and datos["rol"] and datos["rol"] != "Administrador":
        if usuario_id == session.get("usuario_id"):
            errores["rol_id"] = "No puede quitarse a sí mismo el rol de Administrador."
        elif usuario["activo"] and q.administradores_activos() <= 1:
            errores["rol_id"] = "Es el único Administrador activo: el sistema no puede quedarse sin uno."
    if not errores:
        try:
            q.actualizar_usuario(usuario_id, datos)
        except pymysql.err.IntegrityError:
            errores["correo"] = "Ese correo ya tiene una cuenta."
        else:
            if usuario_id == session.get("usuario_id"):
                session["nombre"] = datos["nombre"]     # que el encabezado muestre el nombre nuevo
            flash(f"Cuenta de {datos['nombre']} actualizada.", "exito")
            return redirect(url_for("usuarios.index"))
    flash("Revise los campos marcados.", "error")
    return _formulario("editar", datos, errores, usuario_id)


@bp.route("/<int:usuario_id>/estado", methods=["POST"])
@rol_requerido("Administrador")
def cambiar_estado(usuario_id):
    usuario = q.usuario_por_id(usuario_id) or abort(404)
    activar = request.form.get("activo") == "1"
    if not activar:
        if usuario_id == session.get("usuario_id"):
            flash("No puede desactivar su propia cuenta.", "error")
            return redirect(request.referrer or url_for("usuarios.index"))
        if usuario["rol"] == "Administrador" and usuario["activo"] and q.administradores_activos() <= 1:
            flash("Es el único Administrador activo: el sistema no puede quedarse sin uno.", "error")
            return redirect(request.referrer or url_for("usuarios.index"))
    q.cambiar_activo(usuario_id, activar)
    flash(f"Cuenta de {usuario['nombre']} {'activada' if activar else 'desactivada'}.", "exito")
    return redirect(request.referrer or url_for("usuarios.index"))


@bp.route("/<int:usuario_id>/contrasena", methods=["POST"])
@rol_requerido("Administrador")
def restablecer_contrasena(usuario_id):
    usuario = q.usuario_por_id(usuario_id) or abort(404)
    temporal = f"Temp{secrets.randbelow(10000):04d}{secrets.choice('abcdefghjkmnpqrstuvwxyz')}"
    q.cambiar_contrasena(usuario_id, temporal)
    flash(f"Contraseña temporal de {usuario['nombre']}: {temporal} — anótela, no se vuelve a mostrar.", "aviso")
    return redirect(request.referrer or url_for("usuarios.index"))


# ---------------------------------------------------------------- RF-ROL-04
@bp.route("/permisos")
@rol_requerido("Administrador")
def permisos():
    return render_template("usuarios/permisos.html", roles=ROLES, matriz=matriz_para_tabla())
