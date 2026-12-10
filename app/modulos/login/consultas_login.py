# app/modulos/login/consultas_login.py  —  Equipo E1
# Consultas SQL propias del módulo de inicio de sesión y paneles.
# Solo LEEN datos: E1 nunca escribe en registro_asistencia (eso es de E2).
from app import db


def usuario_por_correo(correo):
    """Cuenta + nombre del rol. Devuelve None si el correo no existe."""
    return db.consultar_uno(
        """SELECT u.usuario_id, u.nombre, u.correo, u.contrasena_hash, u.activo, u.alumno_id,
                  r.nombre AS rol
             FROM usuario u
             JOIN rol r ON r.rol_id = u.rol_id
            WHERE u.correo = %s""",
        (correo,),
    )


# ---------- Panel del personal (Administrador y Orientadora) ----------

def resumen_del_dia(fecha):
    """Cuántos registros hay de cada estatus en una fecha: {"Puntual": 30, "Retardo": 4, ...}."""
    filas = db.consultar(
        "SELECT estatus, COUNT(*) AS total FROM registro_asistencia WHERE fecha = %s GROUP BY estatus",
        (fecha,),
    )
    return {f["estatus"]: f["total"] for f in filas}


def avisos_del_dia(fecha):
    """Avisos de WhatsApp enviados en una fecha (los escribe E4)."""
    fila = db.consultar_uno(
        """SELECT COUNT(*) AS total FROM notificacion
            WHERE estatus_envio = 'Enviado' AND DATE(fecha_hora_envio) = %s""",
        (fecha,),
    )
    return fila["total"]


def ultimos_registros(fecha, limite=10):
    """Últimos registros del día, del más reciente al más antiguo. Las faltas (sin hora) van al final."""
    return db.consultar(
        """SELECT r.hora_entrada, r.estatus, r.origen, a.matricula,
                  CONCAT(a.nombre, ' ', a.apellidos) AS alumno, g.clave AS grupo
             FROM registro_asistencia r
             JOIN alumno a ON a.alumno_id = r.alumno_id
             JOIN grupo g  ON g.grupo_id  = a.grupo_id
            WHERE r.fecha = %s
            ORDER BY r.hora_entrada IS NULL, r.hora_entrada DESC
            LIMIT %s""",
        (fecha, limite),
    )


# ---------- Vistas del alumno y del padre de familia ----------

def datos_alumno(alumno_id):
    return db.consultar_uno(
        """SELECT a.alumno_id, a.matricula, a.nombre, a.apellidos,
                  g.clave AS grupo, g.turno, c.nombre AS carrera
             FROM alumno a
             JOIN grupo g   ON g.grupo_id   = a.grupo_id
             JOIN carrera c ON c.carrera_id = g.carrera_id
            WHERE a.alumno_id = %s""",
        (alumno_id,),
    )


def historial_alumno(alumno_id, limite=20):
    """Registros de asistencia de UN alumno, del más reciente al más antiguo."""
    return db.consultar(
        """SELECT fecha, hora_entrada, hora_salida, estatus
             FROM registro_asistencia
            WHERE alumno_id = %s
            ORDER BY fecha DESC
            LIMIT %s""",
        (alumno_id, limite),
    )


def conteo_alumno(alumno_id):
    """{"Puntual": 3, "Retardo": 1, ...} de todo el historial del alumno."""
    filas = db.consultar(
        "SELECT estatus, COUNT(*) AS total FROM registro_asistencia WHERE alumno_id = %s GROUP BY estatus",
        (alumno_id,),
    )
    return {f["estatus"]: f["total"] for f in filas}


def hijos_del_padre(usuario_id):
    """Alumnos cuyo tutor está vinculado a esta cuenta de padre (tutor.usuario_id)."""
    return db.consultar(
        """SELECT a.alumno_id, a.matricula, CONCAT(a.nombre, ' ', a.apellidos) AS nombre, g.clave AS grupo,
                  (SELECT r.estatus FROM registro_asistencia r WHERE r.alumno_id = a.alumno_id
                    ORDER BY r.fecha DESC LIMIT 1) AS ultimo_estatus,
                  (SELECT MAX(r.fecha) FROM registro_asistencia r WHERE r.alumno_id = a.alumno_id) AS ultima_fecha
             FROM alumno a
             JOIN tutor t ON t.tutor_id = a.tutor_id
             JOIN grupo g ON g.grupo_id = a.grupo_id
            WHERE t.usuario_id = %s AND a.estado = 'Activo'
            ORDER BY a.apellidos, a.nombre""",
        (usuario_id,),
    )


def es_hijo_del_padre(usuario_id, alumno_id):
    """True solo si ese alumno pertenece a ese padre. Es la regla de seguridad de PI-03."""
    fila = db.consultar_uno(
        """SELECT 1 FROM alumno a JOIN tutor t ON t.tutor_id = a.tutor_id
            WHERE a.alumno_id = %s AND t.usuario_id = %s AND a.estado = 'Activo'""",
        (alumno_id, usuario_id),
    )
    return fila is not None


def avisos_del_alumno(alumno_id, limite=10):
    """Avisos de WhatsApp que se enviaron al tutor de este alumno."""
    return db.consultar(
        """SELECT tipo, mensaje, fecha_hora_envio, estatus_envio
             FROM notificacion
            WHERE alumno_id = %s
            ORDER BY fecha_hora_envio DESC
            LIMIT %s""",
        (alumno_id, limite),
    )
