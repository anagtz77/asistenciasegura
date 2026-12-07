
# app/modulos/rfid_panel/consultas_credenciales.py
# Equipo E3 - AsistenciaSegura-CECyTEM
#
# E3 escribe en credencial y tarjeta_prestamo.
# E3 solamente consulta registro_asistencia.

from app import db
from app.comun.tiempo import ahora


# ==========================================================
# FUNCIONES AUXILIARES
# ==========================================================

def actualizar(sql, parametros=None):
    """Ejecuta INSERT, UPDATE o DELETE y devuelve filas afectadas."""

    conexion = db.obtener_conexion()

    try:
        with conexion.cursor() as cursor:
            cursor.execute(sql, parametros or ())
            filas = cursor.rowcount

        conexion.commit()
        return filas

    except Exception:
        conexion.rollback()
        raise

    finally:
        conexion.close()


def misma_fecha(valor, fecha):
    """Compara fechas aunque MySQL devuelva date o texto."""

    return valor is not None and str(valor)[:10] == fecha.isoformat()


# ==========================================================
# INDICADORES
# ==========================================================

def indicadores():
    """Obtiene los indicadores del panel."""

    hoy = ahora().date()

    sql = """
        SELECT
            (
                SELECT COUNT(*)
                FROM credencial
                WHERE estatus = 'Activa'
            ) AS activas,

            (
                SELECT COUNT(*)
                FROM credencial
                WHERE estatus <> 'Activa'
            ) AS no_activas,

            (
                SELECT COUNT(*)
                FROM alumno a
                WHERE a.estado = 'Activo'
                  AND NOT EXISTS (
                      SELECT 1
                      FROM credencial c
                      WHERE c.alumno_id = a.alumno_id
                  )
            ) AS sin_credencial,

            (
                SELECT COUNT(*)
                FROM tarjeta_prestamo
                WHERE activa = 1
                  AND fecha_prestamo = %s
            ) AS prestamos_hoy
    """

    return db.consultar_uno(sql, (hoy,)) or {
        "activas": 0,
        "no_activas": 0,
        "sin_credencial": 0,
        "prestamos_hoy": 0
    }


# ==========================================================
# LISTAR CREDENCIALES
# ==========================================================

def listar_credenciales(texto="", grupo_id=None, estatus=""):

    hoy = ahora().date()

    sql = """
        SELECT
            c.credencial_id,
            c.alumno_id,
            c.uid_rfid,
            c.fecha_asignacion,
            c.estatus,

            a.matricula,
            a.nombre,
            a.apellidos,

            CONCAT(a.nombre, ' ', a.apellidos) AS alumno,

            g.clave AS grupo,
            g.grupo_id,

            (
                SELECT t.etiqueta
                FROM tarjeta_prestamo t
                WHERE t.alumno_id = a.alumno_id
                  AND t.fecha_prestamo = %s
                  AND t.activa = 1
                LIMIT 1
            ) AS prestamo

        FROM credencial c

        INNER JOIN alumno a
            ON a.alumno_id = c.alumno_id

        LEFT JOIN grupo g
            ON g.grupo_id = a.grupo_id

        WHERE 1 = 1
    """

    parametros = [hoy]

    if texto:
        busqueda = f"%{texto.strip()}%"

        sql += """
            AND (
                a.nombre LIKE %s
                OR a.apellidos LIKE %s
                OR a.matricula LIKE %s
                OR c.uid_rfid LIKE %s
            )
        """

        parametros.extend([busqueda] * 4)

    if grupo_id:
        sql += " AND a.grupo_id = %s"
        parametros.append(grupo_id)

    if estatus:
        sql += " AND c.estatus = %s"
        parametros.append(estatus)

    sql += """
        ORDER BY
            g.clave,
            a.apellidos,
            a.nombre
    """

    return db.consultar(sql, tuple(parametros))


# ==========================================================
# ALUMNOS SIN CREDENCIAL
# ==========================================================

def alumnos_sin_credencial():

    sql = """
        SELECT
            a.alumno_id,
            a.matricula,
            a.nombre,
            a.apellidos,
            CONCAT(a.nombre, ' ', a.apellidos) AS nombre_completo,
            g.clave AS grupo

        FROM alumno a

        LEFT JOIN grupo g
            ON g.grupo_id = a.grupo_id

        WHERE a.estado = 'Activo'
          AND NOT EXISTS (
              SELECT 1
              FROM credencial c
              WHERE c.alumno_id = a.alumno_id
          )

        ORDER BY g.clave, a.apellidos, a.nombre
    """

    return db.consultar(sql)


# ==========================================================
# ALUMNOS ACTIVOS
# ==========================================================

def alumnos_activos():

    sql = """
        SELECT
            a.alumno_id,
            a.matricula,
            a.nombre,
            a.apellidos,
            CONCAT(a.nombre, ' ', a.apellidos) AS nombre_completo,
            g.clave AS grupo

        FROM alumno a

        LEFT JOIN grupo g
            ON g.grupo_id = a.grupo_id

        WHERE a.estado = 'Activo'

        ORDER BY g.clave, a.apellidos, a.nombre
    """

    return db.consultar(sql)


# ==========================================================
# BUSCAR CREDENCIAL POR ID
# ==========================================================

def credencial_por_id(credencial_id):

    sql = """
        SELECT
            c.credencial_id,
            c.alumno_id,
            c.uid_rfid,
            c.fecha_asignacion,
            c.estatus,

            a.matricula,
            a.nombre,
            a.apellidos,
            a.estado AS estado_alumno,

            CONCAT(a.nombre, ' ', a.apellidos) AS alumno,

            g.clave AS grupo

        FROM credencial c

        INNER JOIN alumno a
            ON a.alumno_id = c.alumno_id

        LEFT JOIN grupo g
            ON g.grupo_id = a.grupo_id

        WHERE c.credencial_id = %s
        LIMIT 1
    """

    return db.consultar_uno(sql, (credencial_id,))


# ==========================================================
# BUSCAR CREDENCIAL POR UID
# ==========================================================

def buscar_credencial(uid):

    return db.consultar_uno(
        """
        SELECT *
        FROM credencial
        WHERE uid_rfid = %s
        LIMIT 1
        """,
        (uid,)
    )


# ==========================================================
# BUSCAR UID EN USO
# ==========================================================

def uid_en_uso(uid, excepto_credencial_id=None):

    fila = db.consultar_uno(
        """
        SELECT
            CONCAT(
                a.nombre, ' ',
                a.apellidos, ' (',
                a.matricula, ')'
            ) AS quien

        FROM credencial c

        INNER JOIN alumno a
            ON a.alumno_id = c.alumno_id

        WHERE c.uid_rfid = %s
          AND c.credencial_id <> %s
        LIMIT 1
        """,
        (uid, excepto_credencial_id or 0)
    )

    if fila:
        return fila["quien"]

    fila = db.consultar_uno(
        """
        SELECT etiqueta
        FROM tarjeta_prestamo
        WHERE uid_rfid = %s
        LIMIT 1
        """,
        (uid,)
    )

    if fila:
        return f"la tarjeta de préstamo {fila['etiqueta']}"

    return None


# ==========================================================
# CREAR CREDENCIAL
# ==========================================================

def crear_credencial(alumno_id, uid, fecha):

    alumno = db.consultar_uno(
        """
        SELECT alumno_id, estado
        FROM alumno
        WHERE alumno_id = %s
        """,
        (alumno_id,)
    )

    if not alumno:
        raise ValueError("El alumno no existe.")

    if alumno["estado"] != "Activo":
        raise ValueError("El alumno no está activo.")

    existente = db.consultar_uno(
        """
        SELECT credencial_id
        FROM credencial
        WHERE alumno_id = %s
        """,
        (alumno_id,)
    )

    if existente:
        raise ValueError("El alumno ya tiene una credencial.")

    quien = uid_en_uso(uid)

    if quien:
        raise ValueError(f"Esa tarjeta ya está asignada a {quien}.")

    return db.ejecutar(
        """
        INSERT INTO credencial
            (alumno_id, uid_rfid, fecha_asignacion, estatus)
        VALUES (%s, %s, %s, 'Activa')
        """,
        (alumno_id, uid, fecha)
    )


# ==========================================================
# REPONER CREDENCIAL
# ==========================================================

def reponer_credencial(credencial_id, uid, fecha):

    credencial = credencial_por_id(credencial_id)

    if not credencial:
        raise ValueError("La credencial no existe.")

    if credencial["uid_rfid"] == uid:
        raise ValueError("Debes utilizar una tarjeta diferente.")

    quien = uid_en_uso(uid, credencial_id)

    if quien:
        raise ValueError(f"Esa tarjeta ya está asignada a {quien}.")

    return actualizar(
        """
        UPDATE credencial
        SET
            uid_rfid = %s,
            fecha_asignacion = %s,
            estatus = 'Activa'
        WHERE credencial_id = %s
        """,
        (uid, fecha, credencial_id)
    )


# ==========================================================
# CAMBIAR ESTATUS DE CREDENCIAL
# ==========================================================

def cambiar_estatus(credencial_id, estatus):

    estados = ("Activa", "Extraviada", "Inactiva")

    if estatus not in estados:
        raise ValueError("Estatus de credencial no válido.")

    return actualizar(
        """
        UPDATE credencial
        SET estatus = %s
        WHERE credencial_id = %s
        """,
        (estatus, credencial_id)
    )


# ==========================================================
# TARJETAS DE PRÉSTAMO
# ==========================================================

def tarjetas_prestamo(fecha):

    sql = """
        SELECT
            t.prestamo_id,
            t.etiqueta,
            t.uid_rfid,
            t.fecha_prestamo,
            t.alumno_id,
            t.activa,

            CONCAT(a.nombre, ' ', a.apellidos) AS alumno,

            CASE
                WHEN t.alumno_id IS NULL
                    THEN 'Libre'

                WHEN t.fecha_prestamo = %s
                    THEN 'Prestada hoy'

                ELSE 'Pendiente de devolver'
            END AS estado

        FROM tarjeta_prestamo t

        LEFT JOIN alumno a
            ON a.alumno_id = t.alumno_id

        WHERE t.activa = 1

        ORDER BY t.etiqueta
    """

    return db.consultar(sql, (fecha,))


# ==========================================================
# BUSCAR TARJETA DE PRÉSTAMO
# ==========================================================

def buscar_prestamo(uid):

    return db.consultar_uno(
        """
        SELECT *
        FROM tarjeta_prestamo
        WHERE uid_rfid = %s
        LIMIT 1
        """,
        (uid,)
    )


# ==========================================================
# CREAR TARJETA DEL LOTE
# ==========================================================

def crear_tarjeta_prestamo(etiqueta, uid):

    if buscar_prestamo(uid):
        raise ValueError("La tarjeta RFID ya está registrada.")

    if buscar_credencial(uid):
        raise ValueError("El UID ya pertenece a una credencial.")

    return db.ejecutar(
        """
        INSERT INTO tarjeta_prestamo
            (etiqueta, uid_rfid, alumno_id, fecha_prestamo, activa)
        VALUES (%s, %s, NULL, NULL, 1)
        """,
        (etiqueta, uid)
    )


# ==========================================================
# PRESTAR TARJETA
# ==========================================================

def prestar(prestamo_id, alumno_id, fecha):

    alumno = db.consultar_uno(
        """
        SELECT alumno_id, estado
        FROM alumno
        WHERE alumno_id = %s
        """,
        (alumno_id,)
    )

    if not alumno:
        raise ValueError("El alumno no existe.")

    if alumno["estado"] != "Activo":
        raise ValueError("El alumno no está activo.")

    actualizar(
        """
        UPDATE tarjeta_prestamo
        SET
            alumno_id = %s,
            fecha_prestamo = %s

        WHERE prestamo_id = %s
          AND activa = 1
          AND (
              alumno_id IS NULL
              OR fecha_prestamo <> %s
          )
        """,
        (alumno_id, fecha, prestamo_id, fecha)
    )

    fila = db.consultar_uno(
        """
        SELECT alumno_id, fecha_prestamo
        FROM tarjeta_prestamo
        WHERE prestamo_id = %s
          AND activa = 1
        """,
        (prestamo_id,)
    )

    return (
        bool(fila)
        and str(fila["alumno_id"]) == str(alumno_id)
        and misma_fecha(fila["fecha_prestamo"], fecha)
    )


# ==========================================================
# DEVOLVER TARJETA
# ==========================================================

def devolver(prestamo_id):

    return actualizar(
        """
        UPDATE tarjeta_prestamo
        SET
            alumno_id = NULL,
            fecha_prestamo = NULL

        WHERE prestamo_id = %s
          AND activa = 1
          AND alumno_id IS NOT NULL
        """,
        (prestamo_id,)
    )


# ==========================================================
# DAR DE BAJA TARJETA
# ==========================================================

def baja_prestamo(prestamo_id):

    return actualizar(
        """
        UPDATE tarjeta_prestamo
        SET
            activa = 0,
            alumno_id = NULL,
            fecha_prestamo = NULL

        WHERE prestamo_id = %s
          AND activa = 1
        """,
        (prestamo_id,)
    )


# ==========================================================
# RESUMEN DE ASISTENCIA DEL DÍA
# ==========================================================

def resumen_de_hoy(fecha):

    sql = """
        SELECT
            estatus,
            COUNT(*) AS total
        FROM registro_asistencia
        WHERE fecha = %s
        GROUP BY estatus
    """

    filas = db.consultar(sql, (fecha,))

    return {
        fila["estatus"]: fila["total"]
        for fila in (filas or [])
    }
