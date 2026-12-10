# app/modulos/usuarios/consultas_usuarios.py  —  Equipo E6
# Todo el SQL del módulo de usuarios. Las rutas NO escriben SQL: llaman a estas funciones.
from werkzeug.security import generate_password_hash

from app import db

# ---------- Catálogos ----------

def roles():
    return db.consultar("SELECT rol_id, nombre FROM rol ORDER BY rol_id")


def rol_por_id(rol_id):
    return db.consultar_uno("SELECT rol_id, nombre FROM rol WHERE rol_id = %s", (rol_id,))


def alumnos_sin_cuenta(incluir_de_usuario=None):
    """Alumnos activos que aún no tienen cuenta. En edición se incluye el del propio usuario."""
    return db.consultar(
        """SELECT a.alumno_id, a.matricula, CONCAT(a.nombre, ' ', a.apellidos) AS nombre, g.clave AS grupo
             FROM alumno a
             JOIN grupo g ON g.grupo_id = a.grupo_id
            WHERE a.estado = 'Activo'
              AND NOT EXISTS (SELECT 1 FROM usuario u
                               WHERE u.alumno_id = a.alumno_id AND u.usuario_id <> %s)
            ORDER BY g.clave, a.apellidos, a.nombre""",
        (incluir_de_usuario or 0,),
    )


def tutores_sin_cuenta(incluir_de_usuario=None):
    """Tutores sin cuenta de acceso, con el nombre de su(s) hijo(s) para identificarlos."""
    return db.consultar(
        """SELECT t.tutor_id, t.nombre,
                  GROUP_CONCAT(CONCAT(a.nombre, ' ', a.apellidos) ORDER BY a.apellidos SEPARATOR ', ') AS hijos
             FROM tutor t
             LEFT JOIN alumno a ON a.tutor_id = t.tutor_id AND a.estado = 'Activo'
            WHERE t.usuario_id IS NULL OR t.usuario_id = %s
            GROUP BY t.tutor_id, t.nombre
            ORDER BY t.nombre""",
        (incluir_de_usuario or 0,),
    )


# ---------- Consultas de usuarios ----------

def listar_usuarios(texto="", rol_id=None, estado="activos"):
    """Lista con filtros. estado: 'activos' | 'inactivos' | 'todos'."""
    sql = """SELECT u.usuario_id, u.nombre, u.correo, u.activo, r.nombre AS rol,
                    CONCAT(a.nombre, ' ', a.apellidos) AS alumno,
                    (SELECT GROUP_CONCAT(CONCAT(h.nombre, ' ', h.apellidos) ORDER BY h.apellidos SEPARATOR ', ')
                       FROM tutor t JOIN alumno h ON h.tutor_id = t.tutor_id
                      WHERE t.usuario_id = u.usuario_id) AS hijos
               FROM usuario u
               JOIN rol r         ON r.rol_id = u.rol_id
               LEFT JOIN alumno a ON a.alumno_id = u.alumno_id
              WHERE 1 = 1"""
    parametros = []
    if texto:
        sql += " AND (u.nombre LIKE %s OR u.correo LIKE %s)"
        parametros += [f"%{texto}%"] * 2
    if rol_id:
        sql += " AND u.rol_id = %s"
        parametros.append(rol_id)
    if estado == "activos":
        sql += " AND u.activo = 1"
    elif estado == "inactivos":
        sql += " AND u.activo = 0"
    sql += " ORDER BY u.rol_id, u.nombre"
    return db.consultar(sql, parametros)


def usuario_por_id(usuario_id):
    return db.consultar_uno(
        """SELECT u.usuario_id, u.nombre, u.correo, u.rol_id, r.nombre AS rol, u.alumno_id, u.activo,
                  (SELECT t.tutor_id FROM tutor t WHERE t.usuario_id = u.usuario_id LIMIT 1) AS tutor_id
             FROM usuario u
             JOIN rol r ON r.rol_id = u.rol_id
            WHERE u.usuario_id = %s""",
        (usuario_id,),
    )


def correo_en_uso(correo, excepto_usuario_id=None):
    fila = db.consultar_uno("SELECT usuario_id FROM usuario WHERE correo = %s AND usuario_id <> %s",
                            (correo, excepto_usuario_id or 0))
    return fila is not None


def administradores_activos():
    fila = db.consultar_uno(
        """SELECT COUNT(*) AS total FROM usuario u JOIN rol r ON r.rol_id = u.rol_id
            WHERE r.nombre = 'Administrador' AND u.activo = 1"""
    )
    return fila["total"]


# ---------- Escritura (siempre en una TRANSACCIÓN cuando son 2 tablas) ----------

def _en_transaccion(trabajo):
    conexion = db.obtener_conexion()
    try:
        with conexion.cursor() as cursor:
            resultado = trabajo(cursor)
        conexion.commit()
        return resultado
    except Exception:
        conexion.rollback()
        raise


def _vincular_tutor(cursor, usuario_id, tutor_id):
    """Suelta el tutor que tenía esta cuenta y, si hay uno nuevo, lo liga a ella."""
    cursor.execute("UPDATE tutor SET usuario_id = NULL WHERE usuario_id = %s", (usuario_id,))
    if tutor_id:
        cursor.execute("UPDATE tutor SET usuario_id = %s WHERE tutor_id = %s", (usuario_id, tutor_id))


def crear_usuario(datos):
    """Inserta el usuario y, si es padre, vincula su tutor. Todo o nada."""
    def trabajo(cursor):
        cursor.execute(
            """INSERT INTO usuario (nombre, correo, contrasena_hash, rol_id, alumno_id, activo)
               VALUES (%s, %s, %s, %s, %s, 1)""",
            (datos["nombre"], datos["correo"], generate_password_hash(datos["contrasena"]),
             datos["rol_id"], datos["alumno_id"]),
        )
        usuario_id = cursor.lastrowid
        _vincular_tutor(cursor, usuario_id, datos["tutor_id"])
        return usuario_id
    return _en_transaccion(trabajo)


def actualizar_usuario(usuario_id, datos):
    """Actualiza nombre, correo, rol y vínculos. Todo o nada."""
    def trabajo(cursor):
        cursor.execute(
            "UPDATE usuario SET nombre = %s, correo = %s, rol_id = %s, alumno_id = %s WHERE usuario_id = %s",
            (datos["nombre"], datos["correo"], datos["rol_id"], datos["alumno_id"], usuario_id),
        )
        _vincular_tutor(cursor, usuario_id, datos["tutor_id"])
    _en_transaccion(trabajo)


def cambiar_activo(usuario_id, activo):
    db.ejecutar("UPDATE usuario SET activo = %s WHERE usuario_id = %s", (1 if activo else 0, usuario_id))


def cambiar_contrasena(usuario_id, contrasena):
    db.ejecutar("UPDATE usuario SET contrasena_hash = %s WHERE usuario_id = %s",
                (generate_password_hash(contrasena), usuario_id))
