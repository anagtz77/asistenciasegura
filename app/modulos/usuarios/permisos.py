# app/modulos/usuarios/permisos.py  —  Equipo E6
# Matriz de permisos que se MUESTRA en /usuarios/permisos (RF-ROL-04).
# Es solo informativa: quien realmente protege cada pantalla es @rol_requerido en el routes.py de cada equipo.
# Si un equipo cambia los roles de su módulo, E6 actualiza esta lista para que coincida.
from app.comun.auth import ROLES

MATRIZ = [
    # (módulo, dirección, equipo, roles que pueden entrar)
    ("Panel del día", "/panel", "E1", ("Administrador", "Orientadora")),
    ("Mi asistencia", "/mi-asistencia", "E1", ("Alumno",)),
    ("Mis hijos e historial", "/mis-hijos", "E1", ("Padre de familia",)),
    ("Alumnos", "/alumnos/", "Maestra", ("Administrador",)),
    ("Credenciales RFID", "/credenciales/", "E3", ("Administrador",)),
    ("Alertas WhatsApp", "/alertas/", "E4", ("Administrador", "Orientadora")),
    ("Reportes y cierre del día", "/reportes/", "E5", ("Administrador", "Orientadora")),
    ("Usuarios y roles", "/usuarios/", "E6", ("Administrador",)),
]


def matriz_para_tabla():
    """Lista de renglones con un True/False por cada rol, en el orden de ROLES."""
    return [
        {"modulo": modulo, "url": url, "equipo": equipo, "permisos": [rol in roles for rol in ROLES]}
        for modulo, url, equipo, roles in MATRIZ
    ]
