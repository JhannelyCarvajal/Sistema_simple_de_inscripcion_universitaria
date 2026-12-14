from datetime import date

from fastapi import APIRouter, Depends

from ..auxiliares import registrar_auditoria
from ..config import settings
from ..db import connection, cursor
from ..schemas import NotasIn
from ..seguridad import ErrorApp, docente_actual, requerir_rol

router = APIRouter(tags=["docente"])
docente = Depends(requerir_rol("docente"))


def _grupo_del_docente(cur, grupo_id: int, docente_id: int):
    grupo = cur.execute(
        """SELECT g.*, p.nombre AS periodo, p.fecha_inicio, p.fecha_fin, p.activo,
                  m.codigo AS materia_codigo, m.nombre AS materia, m.creditos,
                  a.nombre AS aula
             FROM grupos g
             JOIN periodos_academicos p ON p.id = g.periodo_id
             JOIN materias m ON m.id = g.materia_id
             LEFT JOIN aulas a ON a.id = g.aula_id
            WHERE g.id = %s""",
        (grupo_id,),
    ).fetchone()
    if grupo is None:
        raise ErrorApp(404, "NO_ENCONTRADO", "El grupo no existe")
    if grupo["docente_id"] != docente_id:
        raise ErrorApp(403, "PROHIBIDO", "Ese grupo no pertenece al docente")
    return grupo


@router.get("/api/docente/grupos")
def mis_grupos(
    periodo_id: int | None = None,
    limit: int = 100,
    offset: int = 0,
    doc: dict = Depends(docente_actual),
):
    condiciones = ["g.docente_id = %s"]
    params = [doc["id"]]
    if periodo_id is not None:
        condiciones.append("g.periodo_id = %s")
        params.append(periodo_id)
    with connection() as conn, cursor(conn) as cur:
        filas = cur.execute(
            f"""SELECT g.id, g.paralelo, g.cupo_maximo, g.materia_id, g.periodo_id,
                       v.materia_codigo, v.materia, v.creditos, v.periodo, v.aula,
                       v.inscritos, v.cupos_disponibles,
                       (SELECT COALESCE(json_agg(json_build_object(
                            'dia_semana', h.dia_semana,
                            'hora_inicio', to_char(h.hora_inicio, 'HH24:MI'),
                             'hora_fin', to_char(h.hora_fin, 'HH24:MI'))
                             ORDER BY h.dia_semana, h.hora_inicio), '[]'::json)
                          FROM horarios h WHERE h.grupo_id = g.id) AS horarios
                  FROM grupos g JOIN v_grupos_cupos v ON v.grupo_id = g.id
                 WHERE {' AND '.join(condiciones)}
                 ORDER BY g.periodo_id DESC, v.materia_codigo
                 LIMIT %s OFFSET %s""",
            (*params, limit, offset),
        ).fetchall()
    return [dict(f) for f in filas]


@router.get("/api/docente/grupos/{grupo_id}/inscritos")
def inscritos(grupo_id: int, limit: int = 100, offset: int = 0, doc: dict = Depends(docente_actual)):
    with connection() as conn, cursor(conn) as cur:
        _grupo_del_docente(cur, grupo_id, doc["id"])
        return cur.execute(
            """SELECT i.id AS inscripcion_id, i.estado, i.nota_final, i.fecha_inscripcion,
                      e.id AS estudiante_id, e.codigo, e.cedula,
                      e.nombres || ' ' || e.apellidos AS estudiante
                 FROM inscripciones i JOIN estudiantes e ON e.id = i.estudiante_id
                WHERE i.grupo_id = %s AND i.estado <> 'retirado'
                ORDER BY e.apellidos, e.nombres LIMIT %s OFFSET %s""",
            (grupo_id, limit, offset),
        ).fetchall()


@router.put("/api/docente/grupos/{grupo_id}/notas")
def registrar_notas(grupo_id: int, datos: NotasIn, doc: dict = Depends(docente_actual)):
    if not datos.notas:
        raise ErrorApp(422, "DATO_INVALIDO", "La lista de notas está vacía")
    ids = [n.inscripcion_id for n in datos.notas]
    if len(set(ids)) != len(ids):
        raise ErrorApp(422, "DATO_INVALIDO", "Hay inscripciones repetidas en la lista")
    with connection() as conn, cursor(conn) as cur:
        grupo = _grupo_del_docente(cur, grupo_id, doc["id"])
        if grupo["fecha_inicio"] > date.today():
            raise ErrorApp(409, "PERIODO_NO_INICIADO", "El periodo aún no ha iniciado")
        if grupo["fecha_fin"] < date.today():
            raise ErrorApp(409, "PERIODO_FINALIZADO", "El periodo ya ha terminado; no se pueden cambiar notas")

        inscripciones = {
            f["id"]: f
            for f in cur.execute(
                """SELECT id, estado, nota_final FROM inscripciones
                    WHERE grupo_id = %s AND id = ANY(%s)""",
                (grupo_id, ids),
            ).fetchall()
        }
        for nota in datos.notas:
            fila = inscripciones.get(nota.inscripcion_id)
            if fila is None:
                raise ErrorApp(422, "DATO_INVALIDO", "Una inscripción no pertenece a este grupo")
            if fila["estado"] not in ("inscrito", "aprobado", "reprobado"):
                raise ErrorApp(409, "ESTADO_INVALIDO", "Una inscripción no está activa para calificar")

        usuario_id = cur.execute(
            "SELECT usuario_id FROM docentes WHERE id = %s", (doc["id"],)
        ).fetchone()["usuario_id"]
        with conn.transaction():
            for nota in datos.notas:
                estado = "aprobado" if nota.nota_final >= settings.nota_aprobacion else "reprobado"
                anterior = inscripciones[nota.inscripcion_id]
                cur.execute(
                    "UPDATE inscripciones SET nota_final = %s, estado = %s WHERE id = %s",
                    (nota.nota_final, estado, nota.inscripcion_id),
                )
                registrar_auditoria(
                    cur, usuario_id, "NOTA", "inscripciones", nota.inscripcion_id,
                    {
                        "nota_anterior": float(anterior["nota_final"]) if anterior["nota_final"] is not None else None,
                        "nota_nueva": nota.nota_final,
                        "estado_anterior": anterior["estado"],
                        "estado_nuevo": estado,
                    },
                )
    return {"mensaje": f"Notas registradas para {len(datos.notas)} inscripción(es)"}


@router.get("/api/docente/horario")
def horario_docente(doc: dict = Depends(docente_actual)):
    with connection() as conn, cursor(conn) as cur:
        return cur.execute(
            """SELECT h.id, h.dia_semana,
                      to_char(h.hora_inicio, 'HH24:MI') AS hora_inicio,
                      to_char(h.hora_fin, 'HH24:MI') AS hora_fin,
                      m.codigo AS materia_codigo, m.nombre AS materia,
                      g.paralelo, a.nombre AS aula, p.nombre AS periodo
                 FROM grupos g
                 JOIN horarios h ON h.grupo_id = g.id
                 JOIN materias m ON m.id = g.materia_id
                 JOIN periodos_academicos p ON p.id = g.periodo_id
                 LEFT JOIN aulas a ON a.id = g.aula_id
                WHERE g.docente_id = %s AND p.activo = true
                ORDER BY h.dia_semana, h.hora_inicio""",
            (doc["id"],),
        ).fetchall()
