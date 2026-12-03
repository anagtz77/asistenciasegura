# app/modulos/reportes/consultas_reportes.py
# Equipo E5: E5 SOLO LEE. Nunca escribe en ninguna tabla.
from app import db
from .calculos import ESTATUS


def grupo_por_id(grupo_id):
    sql = """
        SELECT g.grupo_id, g.clave AS nombre, g.clave, g.turno, g.semestre, c.nombre AS carrera
        FROM grupo g
        JOIN carrera c ON c.carrera_id = g.carrera_id
        WHERE g.grupo_id = %s
    """
    return db.consultar_uno(sql, (grupo_id,))


def alumnos_para_selector():
    sql = """
        SELECT a.alumno_id, a.matricula, a.nombre, a.apellidos, g.clave AS grupo
        FROM alumno a
        JOIN grupo g ON g.grupo_id = a.grupo_id
        WHERE a.estado = 'Activo'
        ORDER BY g.clave, a.apellidos, a.nombre
    """
    return db.consultar(sql)


def resumen_grupo(grupo_id, desde, hasta):
    """Una fila por alumno activo del grupo con cuántos registros tiene de cada estatus."""
    sql = """
        SELECT
            a.alumno_id,
            a.matricula,
            a.nombre,
            a.apellidos,
            COALESCE(SUM(r.estatus = 'Puntual'), 0) AS `Puntual`,
            COALESCE(SUM(r.estatus = 'Retardo'), 0) AS `Retardo`,
            COALESCE(SUM(r.estatus = 'Falta'), 0) AS `Falta`,
            COALESCE(SUM(r.estatus = 'Falta justificada'), 0) AS `Falta justificada`,
            COALESCE(SUM(r.estatus = 'Salida anticipada'), 0) AS `Salida anticipada`
        FROM alumno a
        LEFT JOIN registro_asistencia r
            ON r.alumno_id = a.alumno_id
            AND r.fecha BETWEEN %s AND %s
        WHERE a.grupo_id = %s AND a.estado = 'Activo'
        GROUP BY a.alumno_id, a.matricula, a.nombre, a.apellidos
        ORDER BY a.apellidos, a.nombre
    """
    return db.consultar(sql, (desde, hasta, grupo_id))


def registros_grupo(grupo_id, desde, hasta):
    """(alumno_id, fecha, estatus) de todo el grupo en el rango para el detalle por día."""
    sql = """
        SELECT r.alumno_id, r.fecha, r.estatus
        FROM registro_asistencia r
        JOIN alumno a ON a.alumno_id = r.alumno_id
        WHERE a.grupo_id = %s AND a.estado = 'Activo'
          AND r.fecha BETWEEN %s AND %s
        ORDER BY r.fecha
    """
    return db.consultar(sql, (grupo_id, desde, hasta))


def datos_alumno(alumno_id):
    sql = """
        SELECT
            a.alumno_id, a.matricula, a.nombre, a.apellidos, a.grupo_id,
            g.clave AS grupo, g.turno, c.nombre AS carrera,
            t.nombre AS tutor_nombre, '' AS tutor_apellidos,
            t.telefono_whatsapp
        FROM alumno a
        JOIN grupo g ON g.grupo_id = a.grupo_id
        JOIN carrera c ON c.carrera_id = g.carrera_id
        LEFT JOIN tutor t ON t.tutor_id = a.tutor_id
        WHERE a.alumno_id = %s
    """
    return db.consultar_uno(sql, (alumno_id,))


def historial_alumno(alumno_id, desde, hasta):
    sql = """
        SELECT fecha, hora_entrada, hora_salida, estatus, origen
        FROM registro_asistencia
        WHERE alumno_id = %s AND fecha BETWEEN %s AND %s
        ORDER BY fecha
    """
    return db.consultar(sql, (alumno_id, desde, hasta))


def avisos_alumno(alumno_id, desde, hasta):
    """Avisos de WhatsApp al tutor dentro del rango."""
    sql = """
        SELECT tipo, fecha_hora_envio, estatus_envio, mensaje
        FROM notificacion
        WHERE alumno_id = %s AND DATE(fecha_hora_envio) BETWEEN %s AND %s
        ORDER BY fecha_hora_envio
    """
    return db.consultar(sql, (alumno_id, desde, hasta))