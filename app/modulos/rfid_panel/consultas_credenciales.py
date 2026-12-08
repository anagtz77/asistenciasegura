# app/modulos/rfid_panel/consultas_credenciales.py  —  Equipo E3
# SQL del panel de credenciales. E3 escribe en credencial y tarjeta_prestamo; SOLO LEE registro_asistencia.
#
# Las 3 funciones de app/db.py (archivo de la maestra):
#   db.consultar(sql, params)      -> lista de filas (cada fila es un diccionario)
#   db.consultar_uno(sql, params)  -> una fila o None
#   db.ejecutar(sql, params)       -> INSERT / UPDATE / DELETE con commit; regresa el id nuevo (lastrowid)
# Los valores SIEMPRE van con %s y en la tupla de parámetros, nunca pegados al texto del SQL.
from app import db
from app.comun.tiempo import ahora   # hora de México; NO usar CURDATE() (el servidor de Aiven está en otra zona)


# ---------- Credenciales ----------

def indicadores():
    """Los 4 números de arriba de la Pantalla 1, en UNA consulta con 4 subconsultas."""
    hoy = ahora().date()
    return db.consultar_uno(
        """SELECT
             (SELECT COUNT(*) FROM credencial WHERE estatus = 'Activa')  AS activas,
             (SELECT COUNT(*) FROM credencial WHERE estatus <> 'Activa') AS no_activas,
             (SELECT COUNT(*) FROM alumno a
                WHERE a.estado = 'Activo'
                  AND NOT EXISTS (SELECT 1 FROM credencial c WHERE c.alumno_id = a.alumno_id)) AS sin_credencial,
             (SELECT COUNT(*) FROM tarjeta_prestamo
                WHERE activa = 1 AND fecha_prestamo = %s)               AS prestamos_hoy""",
        (hoy,),
    )


def listar_credenciales(texto="", grupo_id=None, estatus=""):
    """La tabla de la Pantalla 1. El SQL se arma por partes: cada filtro se agrega solo si llegó."""
    hoy = ahora().date()
    sql = """SELECT c.credencial_id, c.uid_rfid, c.fecha_asignacion, c.estatus,
                    a.alumno_id, a.matricula, CONCAT(a.nombre, ' ', a.apellidos) AS alumno,
                    g.clave AS grupo,
                    (SELECT t.etiqueta FROM tarjeta_prestamo t
                      WHERE t.alumno_id = a.alumno_id AND t.fecha_prestamo = %s AND t.activa = 1
                      LIMIT 1) AS prestamo
               FROM credencial c
               JOIN alumno a ON a.alumno_id = c.alumno_id
               JOIN grupo g  ON g.grupo_id  = a.grupo_id
              WHERE 1 = 1"""
    parametros = [hoy]          # el primer %s es la fecha de la subconsulta del préstamo
    if texto:
        sql += " AND (a.nombre LIKE %s OR a.apellidos LIKE %s OR a.matricula LIKE %s OR c.uid_rfid LIKE %s)"
        parametros += [f"%{texto}%"] * 4
    if grupo_id:
        sql += " AND a.grupo_id = %s"
        parametros.append(grupo_id)
    if estatus:
        sql += " AND c.estatus = %s"
        parametros.append(estatus)
    sql += " ORDER BY g.clave, a.apellidos, a.nombre"
    return db.consultar(sql, parametros)


def credencial_por_id(credencial_id):
    """Una credencial con los datos del alumno (Pantalla 4, reponer). None si no existe."""
    return db.consultar_uno(
        """SELECT c.credencial_id, c.alumno_id, c.uid_rfid, c.fecha_asignacion, c.estatus,
                  a.matricula, CONCAT(a.nombre, ' ', a.apellidos) AS alumno, g.clave AS grupo
             FROM credencial c
             JOIN alumno a ON a.alumno_id = c.alumno_id
             JOIN grupo g  ON g.grupo_id  = a.grupo_id
            WHERE c.credencial_id = %s""",
        (credencial_id,),
    )


def alumnos_sin_credencial():
    """El select del alta: alumnos activos que todavía no tienen credencial."""
    return db.consultar(
        """SELECT a.alumno_id, a.matricula, CONCAT(a.nombre, ' ', a.apellidos) AS nombre, g.clave AS grupo
             FROM alumno a
             JOIN grupo g ON g.grupo_id = a.grupo_id
            WHERE a.estado = 'Activo'
              AND NOT EXISTS (SELECT 1 FROM credencial c WHERE c.alumno_id = a.alumno_id)
            ORDER BY g.clave, a.apellidos, a.nombre"""
    )


def uid_en_uso(uid, excepto_credencial_id=None):
    """¿Esa tarjeta ya la usa alguien? Revisa las credenciales Y el lote de préstamo.
    Regresa un texto con quién la tiene, o None si está libre.
    excepto_credencial_id: al reponer, no contar la credencial que se está editando."""
    fila = db.consultar_uno(
        """SELECT CONCAT(a.nombre, ' ', a.apellidos, ' (', a.matricula, ')') AS quien
             FROM credencial c JOIN alumno a ON a.alumno_id = c.alumno_id
            WHERE c.uid_rfid = %s AND c.credencial_id <> %s""",
        (uid, excepto_credencial_id or 0),
    )
    if fila:
        return fila["quien"]
    fila = db.consultar_uno("SELECT etiqueta FROM tarjeta_prestamo WHERE uid_rfid = %s", (uid,))
    if fila:
        return f"la tarjeta de préstamo {fila['etiqueta']}"
    return None


def crear_credencial(alumno_id, uid, fecha):
    return db.ejecutar(
        """INSERT INTO credencial (alumno_id, uid_rfid, fecha_asignacion, estatus)
           VALUES (%s, %s, %s, 'Activa')""",
        (alumno_id, uid, fecha),
    )


def reponer_credencial(credencial_id, uid, fecha):
    """La tabla es 1:1 con alumno: reponer = nueva tarjeta en el MISMO renglón (no se inserta otro)."""
    db.ejecutar(
        """UPDATE credencial SET uid_rfid = %s, fecha_asignacion = %s, estatus = 'Activa'
            WHERE credencial_id = %s""",
        (uid, fecha, credencial_id),
    )


def cambiar_estatus(credencial_id, estatus):
    """La ruta ya revisó que estatus sea uno de ESTATUS_CREDENCIAL."""
    db.ejecutar("UPDATE credencial SET estatus = %s WHERE credencial_id = %s", (estatus, credencial_id))


# ---------- Tarjetas de préstamo (tabla tarjeta_prestamo, migración 001) ----------

def tarjetas_prestamo(fecha):
    """El lote con su estado: Libre, Prestada hoy o Pendiente de devolver (prestada otro día)."""
    return db.consultar(
        """SELECT t.prestamo_id, t.etiqueta, t.uid_rfid, t.fecha_prestamo,
                  CONCAT(a.nombre, ' ', a.apellidos) AS alumno,
                  CASE
                    WHEN t.alumno_id IS NULL    THEN 'Libre'
                    WHEN t.fecha_prestamo = %s  THEN 'Prestada hoy'
                    ELSE 'Pendiente de devolver'
                  END AS estado
             FROM tarjeta_prestamo t
             LEFT JOIN alumno a ON a.alumno_id = t.alumno_id
            WHERE t.activa = 1
            ORDER BY t.etiqueta""",
        (fecha,),
    )


def alumnos_activos():
    """El select de 'Prestar una tarjeta'."""
    return db.consultar(
        """SELECT a.alumno_id, a.matricula, CONCAT(a.nombre, ' ', a.apellidos) AS nombre, g.clave AS grupo
             FROM alumno a JOIN grupo g ON g.grupo_id = a.grupo_id
            WHERE a.estado = 'Activo'
            ORDER BY g.clave, a.apellidos, a.nombre"""
    )


def crear_tarjeta_prestamo(etiqueta, uid):
    return db.ejecutar(
        "INSERT INTO tarjeta_prestamo (etiqueta, uid_rfid, activa) VALUES (%s, %s, 1)",
        (etiqueta, uid),
    )


def prestar(prestamo_id, alumno_id, fecha):
    """Presta la tarjeta SOLO si está libre hoy. Regresa True si se prestó.
    El WHERE es el candado: si otra persona ya la prestó hoy, el UPDATE no cambia nada.
    db.ejecutar() no regresa cuántas filas cambió, así que se confirma leyendo la tarjeta."""
    db.ejecutar(
        """UPDATE tarjeta_prestamo SET alumno_id = %s, fecha_prestamo = %s
            WHERE prestamo_id = %s AND activa = 1
              AND (alumno_id IS NULL OR fecha_prestamo <> %s)""",
        (alumno_id, fecha, prestamo_id, fecha),
    )
    fila = db.consultar_uno(
        "SELECT alumno_id, fecha_prestamo FROM tarjeta_prestamo WHERE prestamo_id = %s", (prestamo_id,)
    )
    return bool(fila) and fila["alumno_id"] == alumno_id and fila["fecha_prestamo"] == fecha


def devolver(prestamo_id):
    db.ejecutar(
        "UPDATE tarjeta_prestamo SET alumno_id = NULL, fecha_prestamo = NULL WHERE prestamo_id = %s",
        (prestamo_id,),
    )


def baja_prestamo(prestamo_id):
    """No se borra: se desactiva, para no perder el historial. El lector ya no la acepta."""
    db.ejecutar(
        "UPDATE tarjeta_prestamo SET activa = 0, alumno_id = NULL, fecha_prestamo = NULL WHERE prestamo_id = %s",
        (prestamo_id,),
    )


# ---------- Monitor (solo LEE registro_asistencia) ----------

def resumen_de_hoy(fecha):
    """{'Puntual': 9, 'Retardo': 3, ...} para las 4 tarjetas del monitor."""
    filas = db.consultar(
        "SELECT estatus, COUNT(*) AS total FROM registro_asistencia WHERE fecha = %s GROUP BY estatus",
        (fecha,),
    )
    return {f["estatus"]: f["total"] for f in filas}
