# app/modulos/usuarios/validaciones.py  —  Equipo E6
# Revisa los datos del formulario ANTES de tocar la base de datos.
# Regla: la seguridad se valida aquí, en el servidor. El JavaScript solo ayuda a la vista.
import re

from . import consultas_usuarios as q

PATRON_CORREO = re.compile(r"^[^@\s]+@[^@\s]+\.[a-z]{2,}$", re.IGNORECASE)


def validar_contrasena(contrasena):
    """Devuelve un mensaje de error, o None si la contraseña sirve."""
    if len(contrasena or "") < 8:
        return "Mínimo 8 caracteres."
    if not re.search(r"[A-Za-z]", contrasena) or not re.search(r"\d", contrasena):
        return "Use letras y números."
    return None


def _entero(valor):
    try:
        return int(valor)
    except (TypeError, ValueError):
        return None


def validar_usuario(form, usuario_id=None):
    """Valida el formulario de alta (usuario_id=None) o de edición.
    Devuelve (datos, errores):
      datos   -> diccionario limpio, listo para guardar
      errores -> {"campo": "mensaje"}; si está vacío, todo está bien
    """
    datos = {
        "nombre": " ".join((form.get("nombre") or "").split()),
        "correo": (form.get("correo") or "").strip().lower(),
        "rol_id": _entero(form.get("rol_id")),
        "alumno_id": _entero(form.get("alumno_id")),
        "tutor_id": _entero(form.get("tutor_id")),
        "contrasena": form.get("contrasena") or "",
    }
    errores = {}

    if not 3 <= len(datos["nombre"]) <= 120:
        errores["nombre"] = "Escriba el nombre completo (3 a 120 caracteres)."
    if not PATRON_CORREO.match(datos["correo"]) or len(datos["correo"]) > 120:
        errores["correo"] = "Escriba un correo válido, por ejemplo nombre@cecytem.edu.mx."
    elif q.correo_en_uso(datos["correo"], usuario_id):
        errores["correo"] = "Ese correo ya tiene una cuenta."

    rol = q.rol_por_id(datos["rol_id"]) if datos["rol_id"] else None
    datos["rol"] = rol["nombre"] if rol else None
    if not rol:
        errores["rol_id"] = "Seleccione el rol."

    # Vínculo según el rol: los demás roles no llevan vínculo aunque el formulario mande algo
    if datos["rol"] == "Alumno":
        datos["tutor_id"] = None
        libres = {a["alumno_id"] for a in q.alumnos_sin_cuenta(incluir_de_usuario=usuario_id)}
        if datos["alumno_id"] not in libres:
            errores["alumno_id"] = "Seleccione al alumno al que pertenece esta cuenta."
    elif datos["rol"] == "Padre de familia":
        datos["alumno_id"] = None
        libres = {t["tutor_id"] for t in q.tutores_sin_cuenta(incluir_de_usuario=usuario_id)}
        if datos["tutor_id"] not in libres:
            errores["tutor_id"] = "Seleccione el tutor registrado de esta cuenta."
    else:
        datos["alumno_id"] = datos["tutor_id"] = None

    if usuario_id is None:                    # la contraseña solo se pide en el alta
        error = validar_contrasena(datos["contrasena"])
        if error:
            errores["contrasena"] = error
    return datos, errores
