# app/modulos/alumnos/consultas_alumnos.py  —  Módulo de la maestra: Alumnos
# SQL del padrón de alumnos. Escribe en alumno y tutor; SOLO LEE grupo, carrera y credencial.
#
# Las 3 funciones de app/db.py:
#   db.consultar(sql, params)      -> lista de filas (cada fila es un diccionario)
#   db.consultar_uno(sql, params)  -> una fila o None
#   db.ejecutar(sql, params)       -> INSERT / UPDATE / DELETE con commit; regresa el id nuevo
# Alta, edición e importación tocan DOS tablas (tutor y alumno). Para que no quede un tutor
# sin alumno si algo falla a la mitad, esas funciones usan una TRANSACCIÓN: todo o nada.
from app import db
from .validaciones import telefono_para_bd


# ---------- Lectura ----------

def indicadores():
    """Los 3 números de arriba de la lista."""
    return db.consultar_uno(
        """SELECT
             (SELECT COUNT(*) FROM alumno WHERE estado = 'Activo') AS activos,
             (SELECT COUNT(*) FROM alumno WHERE estado = 'Baja')   AS bajas,
             (SELECT COUNT(*) FROM alumno a
                WHERE a.estado = 'Activo'
                  AND NOT EXISTS (SELECT 1 FROM credencial c WHERE c.alumno_id = a.alumno_id)) AS sin_credencial"""
    )


def listar_alumnos(texto="", grupo_id=None, estado=""):
    """La tabla de la lista. Cada filtro se agrega al SQL solo si llegó."""
    sql = """SELECT a.alumno_id, a.matricula, a.nombre, a.apellidos, a.curp, a.estado,
                    g.clave AS grupo, t.nombre AS tutor, t.telefono_whatsapp,
                    EXISTS (SELECT 1 FROM credencial c
                             WHERE c.alumno_id = a.alumno_id AND c.estatus = 'Activa') AS tiene_credencial
               FROM alumno a
               JOIN grupo g     ON g.grupo_id = a.grupo_id
               LEFT JOIN tutor t ON t.tutor_id = a.tutor_id
              WHERE 1 = 1"""
    parametros = []
    if texto:
        sql += " AND (a.nombre LIKE %s OR a.apellidos LIKE %s OR a.matricula LIKE %s OR a.curp LIKE %s)"
        parametros += [f"%{texto}%"] * 4
    if grupo_id:
        sql += " AND a.grupo_id = %s"
        parametros.append(grupo_id)
    if estado:
        sql += " AND a.estado = %s"
        parametros.append(estado)
    sql += " ORDER BY g.clave, a.apellidos, a.nombre"
    return db.consultar(sql, parametros)


def alumno_por_id(alumno_id):
    """Un alumno con su tutor (para editar). None si no existe."""
    return db.consultar_uno(
        """SELECT a.alumno_id, a.matricula, a.nombre, a.apellidos, a.curp, a.estado, a.grupo_id,
                  CONCAT(a.nombre, ' ', a.apellidos) AS nombre_completo,
                  t.nombre AS tutor_nombre, t.telefono_whatsapp
             FROM alumno a
             LEFT JOIN tutor t ON t.tutor_id = a.tutor_id
            WHERE a.alumno_id = %s""",
        (alumno_id,),
    )


def grupo_existe(grupo_id):
    return db.consultar_uno("SELECT grupo_id FROM grupo WHERE grupo_id = %s", (grupo_id,)) is not None


def grupos_por_clave():
    """{'501': 1, '502': 2, ...} para la importación. Si una clave se repite en varios ciclos
    escolares, se queda con el ciclo más reciente (la consulta va del más viejo al más nuevo)."""
    filas = db.consultar("SELECT grupo_id, clave FROM grupo ORDER BY ciclo_escolar, grupo_id")
    return {fila["clave"].strip().upper(): fila["grupo_id"] for fila in filas}


def matricula_en_uso(matricula, excepto_alumno_id=None):
    """Nombre del alumno que ya tiene esa matrícula, o None."""
    fila = db.consultar_uno(
        "SELECT CONCAT(nombre, ' ', apellidos) AS alumno FROM alumno WHERE matricula = %s AND alumno_id <> %s",
        (matricula, excepto_alumno_id or 0),
    )
    return fila["alumno"] if fila else None


def curp_en_uso(curp, excepto_alumno_id=None):
    """Nombre del alumno que ya tiene esa CURP, o None."""
    fila = db.consultar_uno(
        "SELECT CONCAT(nombre, ' ', apellidos) AS alumno FROM alumno WHERE curp = %s AND alumno_id <> %s",
        (curp, excepto_alumno_id or 0),
    )
    return fila["alumno"] if fila else None


def matriculas_y_curps_existentes():
    """Para la importación: dos conjuntos con lo que ya está en la BD (una sola consulta)."""
    filas = db.consultar("SELECT matricula, curp FROM alumno")
    return {f["matricula"] for f in filas}, {f["curp"] for f in filas}


# ---------- Escritura ----------

def _tutor_id(cursor, nombre, telefono_10):
    """Busca al tutor por su WhatsApp; si no existe lo crea. Regresa su tutor_id.
    Así dos hermanos con el mismo papá comparten UN tutor (y él recibe los avisos de ambos)."""
    telefono = telefono_para_bd(telefono_10)
    cursor.execute("SELECT tutor_id FROM tutor WHERE telefono_whatsapp = %s ORDER BY tutor_id LIMIT 1",
                   (telefono,))
    fila = cursor.fetchone()
    if fila:
        cursor.execute("UPDATE tutor SET nombre = %s WHERE tutor_id = %s", (nombre, fila["tutor_id"]))
        return fila["tutor_id"]
    cursor.execute("INSERT INTO tutor (nombre, telefono_whatsapp) VALUES (%s, %s)", (nombre, telefono))
    return cursor.lastrowid


def _en_transaccion(trabajo):
    """Corre trabajo(cursor) dentro de una transacción: si algo falla, no se guarda NADA."""
    conexion = db.obtener_conexion()
    try:
        with conexion.cursor() as cursor:
            resultado = trabajo(cursor)
        conexion.commit()
        return resultado
    except Exception:
        conexion.rollback()
        raise


def crear_alumno(datos, grupo_id):
    """Alta de un alumno con su tutor. Regresa el alumno_id nuevo."""
    def trabajo(cursor):
        tutor_id = _tutor_id(cursor, datos["tutor_nombre"], datos["tutor_telefono"])
        cursor.execute(
            """INSERT INTO alumno (matricula, nombre, apellidos, grupo_id, curp, estado, tutor_id)
               VALUES (%s, %s, %s, %s, %s, 'Activo', %s)""",
            (datos["matricula"], datos["nombre"], datos["apellidos"], grupo_id, datos["curp"], tutor_id),
        )
        return cursor.lastrowid
    return _en_transaccion(trabajo)


def actualizar_alumno(alumno_id, datos, grupo_id):
    """Edición: cambia los datos del alumno y lo liga al tutor de ese WhatsApp."""
    def trabajo(cursor):
        tutor_id = _tutor_id(cursor, datos["tutor_nombre"], datos["tutor_telefono"])
        cursor.execute(
            """UPDATE alumno
                  SET matricula = %s, nombre = %s, apellidos = %s, grupo_id = %s, curp = %s, tutor_id = %s
                WHERE alumno_id = %s""",
            (datos["matricula"], datos["nombre"], datos["apellidos"], grupo_id, datos["curp"], tutor_id,
             alumno_id),
        )
    _en_transaccion(trabajo)


def cambiar_estado(alumno_id, estado):
    """Baja LÓGICA: no se borra el renglón, porque se perderían sus asistencias.
    Un alumno con estado 'Baja' ya no pasa por el lector (alumno_por_uid pide estado = 'Activo')."""
    db.ejecutar("UPDATE alumno SET estado = %s WHERE alumno_id = %s", (estado, alumno_id))


def importar_alumnos(filas):
    """Inserta TODOS los renglones ya revisados en una sola transacción. Regresa cuántos entraron.
    Cada fila trae los campos de limpiar_datos() más grupo_id."""
    def trabajo(cursor):
        for fila in filas:
            tutor_id = _tutor_id(cursor, fila["tutor_nombre"], fila["tutor_telefono"])
            cursor.execute(
                """INSERT INTO alumno (matricula, nombre, apellidos, grupo_id, curp, estado, tutor_id)
                   VALUES (%s, %s, %s, %s, %s, 'Activo', %s)""",
                (fila["matricula"], fila["nombre"], fila["apellidos"], fila["grupo_id"], fila["curp"], tutor_id),
            )
        return len(filas)
    return _en_transaccion(trabajo)
