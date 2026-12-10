# app/modulos/rfid_api/consultas_rfid.py — Equipo E2
# SQL de E2. E2 es el ÚNICO equipo que escribe en registro_asistencia.
#
# Se usan las 3 funciones de app/db.py (archivo de la maestra):
#   db.consultar(sql, params)      -> lista de filas
#   db.consultar_uno(sql, params)  -> una fila o None
#   db.ejecutar(sql, params)       -> INSERT / UPDATE con commit; regresa el id nuevo
# (db.connection NO existe: por eso fallaba todo.)

from app import db


def registro_del_dia(alumno_id, fecha):
    """El registro de hoy del alumno, o None. UNO por alumno por día."""

    sql = """
        SELECT registro_id, hora_entrada, hora_salida, estatus
        FROM registro_asistencia
        WHERE alumno_id = %s
          AND fecha = %s
        LIMIT 1
    """
    return db.consultar_uno(sql, (alumno_id, fecha))


def insertar_entrada(alumno_id, horario_id, fecha, hora, estatus, origen):
    """Inserta la entrada y devuelve el ID del registro."""

    sql = """
        INSERT INTO registro_asistencia
        (alumno_id, horario_id, fecha, hora_entrada, estatus, origen)
        VALUES (%s, %s, %s, %s, %s, %s)
    """
    return db.ejecutar(sql, (alumno_id, horario_id, fecha, hora, estatus, origen))


def marcar_salida(registro_id, hora, estatus):
    """Registra la hora de salida y actualiza el estatus."""

    sql = """
        UPDATE registro_asistencia
        SET hora_salida = %s,
            estatus = %s
        WHERE registro_id = %s
    """
    db.ejecutar(sql, (hora, estatus, registro_id))


def alumno_por_prestamo(uid, fecha):
    """
    Busca al alumno al que se le prestó HOY esa tarjeta.

    La tarjeta debe estar activa, el préstamo debe corresponder
    a la fecha actual y el alumno debe estar activo.
    """

    sql = """
        SELECT a.alumno_id, a.matricula, a.nombre, a.apellidos, a.grupo_id
        FROM tarjeta_prestamo tp
        INNER JOIN alumno a
            ON a.alumno_id = tp.alumno_id
        WHERE tp.uid_rfid = %s
          AND tp.activa = 1
          AND tp.fecha_prestamo = %s
          AND a.estado = 'Activo'
        LIMIT 1
    """
    return db.consultar_uno(sql, (uid, fecha))


def alumnos_sin_registro(fecha, dia_semana, turno):
    """
    Busca alumnos activos con horario ese día
    que todavía no tienen registro de asistencia.
    El horario es del GRUPO, no del alumno.
    Solo los del TURNO que se está cerrando: si no, al cerrar el matutino
    les pondría Falta a los del vespertino que todavía no llegan.
    """

    sql = """
        SELECT
            a.alumno_id,
            a.nombre,
            a.apellidos,
            h.horario_id
        FROM alumno a
        INNER JOIN horario h
            ON h.grupo_id = a.grupo_id
        INNER JOIN grupo g
            ON g.grupo_id = a.grupo_id
        WHERE a.estado = 'Activo'
          AND h.dia_semana = %s
          AND g.turno = %s
          AND NOT EXISTS (
              SELECT 1
              FROM registro_asistencia r
              WHERE r.alumno_id = a.alumno_id
                AND r.fecha = %s
          )
    """
    return db.consultar(sql, (dia_semana, turno, fecha))


def insertar_falta(alumno_id, horario_id, fecha):
    """
    Inserta una Falta de origen Sistema.
    No registra hora de entrada ni hora de salida.
    """

    sql = """
        INSERT INTO registro_asistencia
        (alumno_id, horario_id, fecha, estatus, origen)
        VALUES (%s, %s, %s, %s, %s)
    """
    return db.ejecutar(sql, (alumno_id, horario_id, fecha, "Falta", "Sistema"))
