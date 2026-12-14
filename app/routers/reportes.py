import csv
import io

from fastapi import APIRouter, Depends, Response

from ..db import connection, cursor
from ..seguridad import requerir_rol

router = APIRouter(prefix="/api/admin", tags=["reportes"])
admin = Depends(requerir_rol("administrador"))


@router.get("/dashboard")
def dashboard(_=admin):
    with connection() as conn, cursor(conn) as cur:
        fila = cur.execute(
            """SELECT
                 (SELECT COUNT(*) FROM estudiantes WHERE estado = 'activo') AS estudiantes_activos,
                 (SELECT COUNT(*) FROM docentes d JOIN usuarios u ON u.id = d.usuario_id
                   WHERE u.activo = true) AS docentes,
                 (SELECT COUNT(*) FROM grupos g JOIN periodos_academicos p ON p.id = g.periodo_id
                   WHERE p.activo = true) AS grupos_periodo_activo,
                 (SELECT COUNT(*) FROM inscripciones WHERE estado <> 'retirado') AS inscripciones_activas,
                 (SELECT COUNT(*) FROM v_grupos_cupos
                   WHERE cupos_disponibles = 0) AS grupos_llenos,
                 (SELECT nombre FROM periodos_academicos WHERE activo = true LIMIT 1) AS periodo_activo"""
        ).fetchone()
    return dict(fila)


@router.get("/reportes/ocupacion")
def ocupacion(
    periodo_id: int | None = None,
    solo_activos: bool = False,
    csv_export: bool = False,
    _=admin,
):
    condiciones, params = [], []
    if periodo_id is not None:
        condiciones.append("v.periodo_id = %s")
        params.append(periodo_id)
    if solo_activos:
        condiciones.append("p.activo = true")
    where = "WHERE " + " AND ".join(condiciones) if condiciones else ""
    consulta = f"""
        SELECT v.grupo_id, v.periodo, v.materia_codigo, v.materia, v.paralelo,
               v.docente, v.aula, v.cupo_maximo, v.inscritos, v.cupos_disponibles,
               ROUND(v.inscritos * 100.0 / NULLIF(v.cupo_maximo, 0), 1) AS porcentaje
          FROM v_grupos_cupos v
          JOIN grupos g ON g.id = v.grupo_id
          JOIN periodos_academicos p ON p.id = g.periodo_id
          {where}
         ORDER BY v.periodo DESC, v.materia_codigo, v.paralelo
    """
    with connection() as conn, cursor(conn) as cur:
        filas = cur.execute(consulta, params).fetchall()
    datos = [dict(f) for f in filas]
    if not csv_export:
        return datos

    salida = io.StringIO()
    columnas = [
        "grupo_id", "periodo", "materia_codigo", "materia", "paralelo", "docente",
        "aula", "cupo_maximo", "inscritos", "cupos_disponibles", "porcentaje",
    ]
    escritor = csv.DictWriter(salida, fieldnames=columnas, extrasaction="ignore")
    escritor.writeheader()
    escritor.writerows(datos)
    return Response(
        content="\ufeff" + salida.getvalue(),
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": 'attachment; filename="ocupacion.csv"'},
    )


@router.get("/auditoria")
def auditoria(limit: int = 100, offset: int = 0, _=admin):
    with connection() as conn, cursor(conn) as cur:
        return cur.execute(
            """SELECT a.id, a.usuario_id, u.email, a.accion, a.tabla, a.registro_id,
                      a.detalles, a.creado_en
                 FROM auditoria a LEFT JOIN usuarios u ON u.id = a.usuario_id
                ORDER BY a.creado_en DESC, a.id DESC LIMIT %s OFFSET %s""",
            (limit, offset),
        ).fetchall()


@router.get("/reportes/sin-inscripciones")
def sin_inscripciones(limit: int = 100, offset: int = 0, _=admin):
    with connection() as conn, cursor(conn) as cur:
        return cur.execute(
            """SELECT e.id, e.codigo, e.cedula, e.nombres, e.apellidos, c.nombre AS carrera
                 FROM estudiantes e
                 JOIN carreras c ON c.id = e.carrera_id
                WHERE e.estado = 'activo'
                  AND NOT EXISTS (
                      SELECT 1 FROM inscripciones i
                        JOIN grupos g ON g.id = i.grupo_id
                        JOIN periodos_academicos p ON p.id = g.periodo_id
                       WHERE i.estudiante_id = e.id AND p.activo = true
                         AND i.estado <> 'retirado')
                ORDER BY e.apellidos, e.nombres LIMIT %s OFFSET %s""",
            (limit, offset),
        ).fetchall()
