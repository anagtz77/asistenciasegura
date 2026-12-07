# app/modulos/alertas/consultas_alertas.py  —  Equipo E4
# E4 es el ÚNICO equipo que escribe en notificacion. Solo LEE registro_asistencia, alumno y tutor.
from app import db
<<<<<<< HEAD

=======
 
>>>>>>> main
def datos_para_aviso(registro_id):
    """Registro + alumno + teléfono del tutor, o None."""
    return db.consultar_uno(
        """SELECT r.registro_id, r.alumno_id, r.fecha, r.hora_entrada, r.hora_salida, r.estatus,
                  CONCAT(a.nombre, ' ', a.apellidos) AS alumno, t.telefono_whatsapp
             FROM registro_asistencia r
             JOIN alumno a ON a.alumno_id = r.alumno_id
             LEFT JOIN tutor t ON t.tutor_id = a.tutor_id
            WHERE r.registro_id = %s""",
        (registro_id,),
    )
<<<<<<< HEAD

=======
 
>>>>>>> main
def aviso_existente(registro_id, tipo):
    """PI-08: un solo aviso por incidencia (mismo registro y mismo tipo)."""
    return db.consultar_uno(
        "SELECT notificacion_id FROM notificacion WHERE registro_id = %s AND tipo = %s",
        (registro_id, tipo),
    )
<<<<<<< HEAD

=======
 
>>>>>>> main
def insertar_aviso(alumno_id, registro_id, tipo, mensaje, momento):
    return db.ejecutar(
        """INSERT INTO notificacion (alumno_id, registro_id, tipo, mensaje, fecha_hora_envio, estatus_envio)
           VALUES (%s, %s, %s, %s, %s, 'Pendiente')""",
        (alumno_id, registro_id, tipo, mensaje, momento),
    )
<<<<<<< HEAD

=======
 
>>>>>>> main
def actualizar_envio(notificacion_id, estatus, momento):
    db.ejecutar(
        "UPDATE notificacion SET estatus_envio = %s, fecha_hora_envio = %s WHERE notificacion_id = %s",
        (estatus, momento, notificacion_id),
    )
<<<<<<< HEAD

=======
 
>>>>>>> main
def aviso_por_id(notificacion_id):
    return db.consultar_uno(
        """SELECT n.*, CONCAT(a.nombre, ' ', a.apellidos) AS alumno, t.telefono_whatsapp
             FROM notificacion n
             JOIN alumno a ON a.alumno_id = n.alumno_id
             LEFT JOIN tutor t ON t.tutor_id = a.tutor_id
            WHERE n.notificacion_id = %s""",
        (notificacion_id,),
    )
<<<<<<< HEAD

=======
 
>>>>>>> main
def indicadores(fecha):
    filas = db.consultar(
        """SELECT estatus_envio, COUNT(*) AS total FROM notificacion
            WHERE DATE(fecha_hora_envio) = %s GROUP BY estatus_envio""",
        (fecha,),
    )
    return {f["estatus_envio"]: f["total"] for f in filas}
<<<<<<< HEAD

=======
 
>>>>>>> main
def listar_avisos(fecha=None, tipo="", estatus="", texto=""):
    sql = """SELECT n.notificacion_id, n.tipo, n.mensaje, n.fecha_hora_envio, n.estatus_envio,
                    a.matricula, CONCAT(a.nombre, ' ', a.apellidos) AS alumno, g.clave AS grupo,
                    t.telefono_whatsapp
               FROM notificacion n
               JOIN alumno a ON a.alumno_id = n.alumno_id
               JOIN grupo g ON g.grupo_id = a.grupo_id
               LEFT JOIN tutor t ON t.tutor_id = a.tutor_id
              WHERE 1 = 1"""
    parametros = []
    if fecha:
        sql += " AND DATE(n.fecha_hora_envio) = %s"
        parametros.append(fecha)
    if tipo:
        sql += " AND n.tipo = %s"
        parametros.append(tipo)
    if estatus:
        sql += " AND n.estatus_envio = %s"
        parametros.append(estatus)
    if texto:
        sql += " AND (a.nombre LIKE %s OR a.apellidos LIKE %s OR a.matricula LIKE %s)"
        parametros += [f"%{texto}%"] * 3
    sql += " ORDER BY n.fecha_hora_envio DESC LIMIT 200"
<<<<<<< HEAD
    return db.consultar(sql, parametros)
=======
    return db.consultar(sql, parametros)
>>>>>>> main
