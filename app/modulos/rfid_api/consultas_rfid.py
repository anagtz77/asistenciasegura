# app/modulos/rfid_api/consultas_rfid.py — Equipo E2
# SQL de E2. E2 es el ÚNICO equipo que escribe en registro_asistencia.

from app import db


def registro_del_dia(alumno_id, fecha):
    """El registro de hoy del alumno, o None. UNO por alumno por día."""

    sql = """
        SELECT *
        FROM registro_asistencia
        WHERE alumno_id = %s
          AND fecha = %s
        LIMIT 1
    """

    with db.connection.cursor() as cursor:
        cursor.execute(sql, (alumno_id, fecha))
        return cursor.fetchone()


def insertar_entrada(alumno_id, horario_id, fecha, hora, estatus, origen):
    """Inserta la entrada y devuelve el ID del registro."""

    sql = """
        INSERT INTO registro_asistencia
        (alumno_id, horario_id, fecha, hora_entrada, estatus, origen)
        VALUES (%s, %s, %s, %s, %s, %s)
    """

    with db.connection.cursor() as cursor:
        cursor.execute(
            sql,
            (alumno_id, horario_id, fecha, hora, estatus, origen)
        )

        registro_id = cursor.lastrowid

    db.connection.commit()

    return registro_id


def marcar_salida(registro_id, hora, estatus):
    """Registra la hora de salida y actualiza el estatus."""

    sql = """
        UPDATE registro_asistencia
        SET hora_salida = %s,
            estatus = %s
        WHERE id = %s
    """

    with db.connection.cursor() as cursor:
        cursor.execute(sql, (hora, estatus, registro_id))

    db.connection.commit()


def alumno_por_prestamo(uid, fecha):
    """
    Busca al alumno al que se le prestó HOY esa tarjeta.

    La tarjeta debe estar activa, el préstamo debe corresponder
    a la fecha actual y el alumno debe estar activo.
    """

    sql = """
        SELECT a.*
        FROM tarjeta_prestamo tp
        INNER JOIN alumno a
            ON a.id = tp.alumno_id
        WHERE tp.uid = %s
          AND tp.activa = 1
          AND tp.fecha_prestamo = %s
          AND a.activo = 1
        LIMIT 1
    """

    with db.connection.cursor() as cursor:
        cursor.execute(sql, (uid, fecha))
        return cursor.fetchone()


def alumnos_sin_registro(fecha, dia_semana):
    """
    Busca alumnos activos con horario ese día
    que todavía no tienen registro de asistencia.
    """

    sql = """
        SELECT
            a.id AS alumno_id,
            a.nombre,
            a.apellidos,
            h.id AS horario_id
        FROM alumno a
        INNER JOIN horario h
            ON h.alumno_id = a.id
        WHERE a.activo = 1
          AND h.dia_semana = %s
          AND NOT EXISTS (
              SELECT 1
              FROM registro_asistencia r
              WHERE r.alumno_id = a.id
                AND r.fecha = %s
          )
    """

    with db.connection.cursor() as cursor:
        cursor.execute(sql, (dia_semana, fecha))
        return cursor.fetchall()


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

    with db.connection.cursor() as cursor:
        cursor.execute(
            sql,
            (alumno_id, horario_id, fecha, "Falta", "Sistema")
        )

        registro_id = cursor.lastrowid

    db.connection.commit()

    return registro_id
