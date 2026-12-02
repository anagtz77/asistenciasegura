# app/modulos/alertas/consultas_alertas.py  —  Equipo E4
# E4 es el ÚNICO equipo que escribe en notificacion. Solo LEE registro_asistencia, alumno y tutor.
from app import db


def _consultar_uno(sql, params=None):
    res = db.session.execute(db.text(sql), params or {})
    fila = res.mappings().first()
    return dict(fila) if fila else None


def _consultar_todos(sql, params=None):
    res = db.session.execute(db.text(sql), params or {})
    return [dict(fila) for fila in res.mappings().all()]


def _ejecutar(sql, params=None):
    res = db.session.execute(db.text(sql), params or {})
    db.session.commit()
    return res


def datos_para_aviso(registro_id):
    """Registro + alumno + teléfono del tutor, o None."""
    sql = """
        SELECT
            r.id AS registro_id,
            r.alumno_id,
            r.fecha,
            r.hora_entrada,
            r.hora_salida,
            r.estatus AS estatus_asistencia,
            a.nombre AS alumno_nombre,
            a.matricula,
            a.grupo,
            t.telefono AS telefono_tutor
        FROM registro_asistencia r
        INNER JOIN alumno a ON a.id = r.alumno_id
        LEFT JOIN tutor t ON t.id = a.tutor_id
        WHERE r.id = :registro_id
        LIMIT 1
    """
    return _consultar_uno(sql, {"registro_id": registro_id})


def aviso_existente(registro_id, tipo):
    """PI-08: un solo aviso por incidencia (mismo registro y mismo tipo)."""
    sql = """
        SELECT id
        FROM notificacion
        WHERE registro_id = :registro_id
          AND tipo = :tipo
        LIMIT 1
    """
    return _consultar_uno(sql, {"registro_id": registro_id, "tipo": tipo}) is not None


def insertar_aviso(alumno_id, registro_id, tipo, mensaje, momento):
    sql = """
        INSERT INTO notificacion (alumno_id, registro_id, tipo, mensaje, estatus, creado_en)
        VALUES (:alumno_id, :registro_id, :tipo, :mensaje, 'Pendiente', :momento)
    """
    res = _ejecutar(
        sql,
        {
            "alumno_id": alumno_id,
            "registro_id": registro_id,
            "tipo": tipo,
            "mensaje": mensaje,
            "momento": momento,
        },
    )
    return res.lastrowid


def actualizar_envio(notificacion_id, estatus, momento):
    sql = """
        UPDATE notificacion
        SET estatus = :estatus,
            enviado_en = :momento
        WHERE id = :notificacion_id
    """
    _ejecutar(
        sql,
        {
            "notificacion_id": notificacion_id,
            "estatus": estatus,
            "momento": momento,
        },
    )


def aviso_por_id(notificacion_id):
    sql = """
        SELECT
            n.id,
            n.alumno_id,
            n.registro_id,
            n.tipo,
            n.mensaje,
            n.estatus,
            n.creado_en,
            n.enviado_en,
            a.nombre AS alumno_nombre,
            a.matricula,
            a.grupo,
            t.telefono AS telefono_tutor
        FROM notificacion n
        INNER JOIN alumno a ON a.id = n.alumno_id
        LEFT JOIN tutor t ON t.id = a.tutor_id
        WHERE n.id = :notificacion_id
        LIMIT 1
    """
    return _consultar_uno(sql, {"notificacion_id": notificacion_id})


def indicadores(fecha):
    sql = """
        SELECT
            COALESCE(SUM(CASE WHEN estatus = 'Enviado' THEN 1 ELSE 0 END), 0) AS enviados,
            COALESCE(SUM(CASE WHEN estatus = 'Fallido' THEN 1 ELSE 0 END), 0) AS fallidos,
            COALESCE(SUM(CASE WHEN estatus = 'Pendiente' THEN 1 ELSE 0 END), 0) AS pendientes
        FROM notificacion
        WHERE DATE(creado_en) = :fecha
    """
    fila = _consultar_uno(sql, {"fecha": fecha})
    return fila or {"enviados": 0, "fallidos": 0, "pendientes": 0}


def listar_avisos(fecha=None, tipo="", estatus="", texto=""):
    sql = """
        SELECT
            n.id,
            n.alumno_id,
            n.registro_id,
            n.tipo,
            n.mensaje,
            n.estatus,
            n.creado_en,
            n.enviado_en,
            a.nombre AS alumno_nombre,
            a.matricula,
            a.grupo,
            t.telefono AS telefono_tutor
        FROM notificacion n
        INNER JOIN alumno a ON a.id = n.alumno_id
        LEFT JOIN tutor t ON t.id = a.tutor_id
        WHERE 1 = 1
    """
    params = {}

    if fecha:
        sql += " AND DATE(n.creado_en) = :fecha"
        params["fecha"] = fecha

    if tipo:
        sql += " AND n.tipo = :tipo"
        params["tipo"] = tipo

    if estatus:
        sql += " AND n.estatus = :estatus"
        params["estatus"] = estatus

    if texto and texto.strip():
        sql += " AND (a.nombre LIKE :texto OR a.matricula LIKE :texto OR n.mensaje LIKE :texto)"
        params["texto"] = f"%{texto.strip()}%"

    sql += " ORDER BY n.id DESC"
    return _consultar_todos(sql, params)