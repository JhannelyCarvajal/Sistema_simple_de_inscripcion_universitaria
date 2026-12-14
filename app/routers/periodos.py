from fastapi import APIRouter, Depends

from ..auxiliares import actualizar, horarios_grupo, obtener_o_404, registrar_auditoria
from ..db import connection, cursor
from ..schemas import AulaIn, GrupoIn, HorarioIn, PeriodoIn
from ..seguridad import ErrorApp, requerir_rol, usuario_actual

router = APIRouter(tags=["periodos, aulas, grupos y horarios"])
admin = Depends(requerir_rol("administrador"))
cualquiera = Depends(usuario_actual)


@router.get("/api/periodos")
def listar_periodos(q: str = "", limit: int = 100, offset: int = 0, _=cualquiera):
    with connection() as conn, cursor(conn) as cur:
        return cur.execute(
            """SELECT * FROM periodos_academicos
                WHERE %s = '' OR nombre ILIKE %s
                ORDER BY fecha_inicio DESC LIMIT %s OFFSET %s""",
            (q, f"%{q}%", limit, offset),
        ).fetchall()


@router.post("/api/periodos", status_code=201)
def crear_periodo(datos: PeriodoIn, _=admin):
    with connection() as conn, cursor(conn) as cur:
        return cur.execute(
            """INSERT INTO periodos_academicos
               (nombre, fecha_inicio, fecha_fin, inscripcion_inicio, inscripcion_fin)
               VALUES (%s, %s, %s, %s, %s) RETURNING *""",
            (
                datos.nombre,
                datos.fecha_inicio,
                datos.fecha_fin,
                datos.inscripcion_inicio,
                datos.inscripcion_fin,
            ),
        ).fetchone()


@router.put("/api/periodos/{periodo_id}")
def editar_periodo(periodo_id: int, datos: PeriodoIn, _=admin):
    with connection() as conn, cursor(conn) as cur:
        obtener_o_404(cur, "periodos_academicos", periodo_id)
        actualizar(cur, "periodos_academicos", periodo_id, datos.model_dump(exclude_unset=True))
        return cur.execute(
            "SELECT * FROM periodos_academicos WHERE id = %s", (periodo_id,)
        ).fetchone()


@router.delete("/api/periodos/{periodo_id}")
def eliminar_periodo(periodo_id: int, _=admin):
    with connection() as conn, cursor(conn) as cur:
        obtener_o_404(cur, "periodos_academicos", periodo_id)
        if cur.execute("SELECT 1 FROM grupos WHERE periodo_id = %s LIMIT 1", (periodo_id,)).fetchone():
            raise ErrorApp(409, "REFERENCIA_INVALIDA", "No se puede eliminar: el periodo tiene grupos")
        cur.execute("DELETE FROM periodos_academicos WHERE id = %s", (periodo_id,))
    return {"mensaje": "Periodo eliminado"}


@router.post("/api/periodos/{periodo_id}/activar")
def activar_periodo(periodo_id: int, usuario: dict = admin):
    with connection() as conn, cursor(conn) as cur:
        obtener_o_404(cur, "periodos_academicos", periodo_id)
        with conn.transaction():
            cur.execute("UPDATE periodos_academicos SET activo = false WHERE activo = true")
            cur.execute(
                "UPDATE periodos_academicos SET activo = true WHERE id = %s", (periodo_id,)
            )
            registrar_auditoria(cur, usuario["id"], "ACTIVAR_PERIODO", "periodos_academicos", periodo_id)
    return {"mensaje": "Periodo activado", "periodo_id": periodo_id}


@router.get("/api/aulas")
def listar_aulas(q: str = "", limit: int = 100, offset: int = 0, _=cualquiera):
    with connection() as conn, cursor(conn) as cur:
        return cur.execute(
            """SELECT * FROM aulas
                WHERE %s = '' OR nombre ILIKE %s
                ORDER BY nombre LIMIT %s OFFSET %s""",
            (q, f"%{q}%", limit, offset),
        ).fetchall()


@router.post("/api/aulas", status_code=201)
def crear_aula(datos: AulaIn, _=admin):
    with connection() as conn, cursor(conn) as cur:
        return cur.execute(
            "INSERT INTO aulas (nombre, capacidad) VALUES (%s, %s) RETURNING *",
            (datos.nombre, datos.capacidad),
        ).fetchone()


@router.put("/api/aulas/{aula_id}")
def editar_aula(aula_id: int, datos: AulaIn, _=admin):
    with connection() as conn, cursor(conn) as cur:
        obtener_o_404(cur, "aulas", aula_id)
        valores = datos.model_dump(exclude_unset=True)
        if valores.get("capacidad") is not None:
            maximo = cur.execute(
                "SELECT COALESCE(MAX(cupo_maximo), 0) AS n FROM grupos WHERE aula_id = %s",
                (aula_id,),
            ).fetchone()["n"]
            if maximo > valores["capacidad"]:
                raise ErrorApp(
                    409, "CAPACIDAD_INSUFICIENTE",
                    f"No se puede bajar la capacidad a {valores['capacidad']}: hay grupos con cupo de {maximo}",
                )
        actualizar(cur, "aulas", aula_id, valores)
        return cur.execute("SELECT * FROM aulas WHERE id = %s", (aula_id,)).fetchone()


@router.delete("/api/aulas/{aula_id}")
def eliminar_aula(aula_id: int, _=admin):
    with connection() as conn, cursor(conn) as cur:
        obtener_o_404(cur, "aulas", aula_id)
        if cur.execute("SELECT 1 FROM grupos WHERE aula_id = %s LIMIT 1", (aula_id,)).fetchone():
            raise ErrorApp(409, "REFERENCIA_INVALIDA", "No se puede eliminar: el aula está asignada a grupos")
        cur.execute("DELETE FROM aulas WHERE id = %s", (aula_id,))
    return {"mensaje": "Aula eliminada"}


def _validar_grupo(cur, valores: dict, grupo_id: int | None = None):
    if valores.get("aula_id"):
        aula = obtener_o_404(cur, "aulas", valores["aula_id"])
        if valores.get("cupo_maximo") and valores["cupo_maximo"] > aula["capacidad"]:
            raise ErrorApp(
                422, "DATO_INVALIDO",
                f"El cupo no puede superar la capacidad del aula ({aula['capacidad']})",
            )
    if valores.get("docente_id"):
        obtener_o_404(cur, "docentes", valores["docente_id"])
    if valores.get("materia_id"):
        obtener_o_404(cur, "materias", valores["materia_id"])
    if valores.get("periodo_id"):
        obtener_o_404(cur, "periodos_academicos", valores["periodo_id"])
    if grupo_id and valores.get("cupo_maximo"):
        inscritos = cur.execute(
            """SELECT COUNT(*) AS n FROM inscripciones
                WHERE grupo_id = %s AND estado <> 'retirado'""",
            (grupo_id,),
        ).fetchone()["n"]
        if inscritos > valores["cupo_maximo"]:
            raise ErrorApp(
                409, "CUPO_INSUFICIENTE",
                f"No se puede bajar el cupo por debajo de los {inscritos} inscritos actuales",
            )


def _listar_grupos(cur, where: list[str], params: list, limit: int, offset: int):
    sql = f"""
        SELECT g.id, g.materia_id, g.periodo_id, g.docente_id, g.aula_id,
               g.paralelo, g.cupo_maximo, v.*,
               (SELECT COALESCE(json_agg(json_build_object(
                    'id', h.id, 'dia_semana', h.dia_semana,
                    'hora_inicio', to_char(h.hora_inicio, 'HH24:MI'),
                     'hora_fin', to_char(h.hora_fin, 'HH24:MI'))
                     ORDER BY h.dia_semana, h.hora_inicio), '[]'::json)
                  FROM horarios h WHERE h.grupo_id = g.id) AS horarios
          FROM grupos g JOIN v_grupos_cupos v ON v.grupo_id = g.id
         {where}
         ORDER BY g.id LIMIT %s OFFSET %s
    """
    return cur.execute(sql, (*params, limit, offset)).fetchall()


@router.get("/api/grupos")
def listar_grupos(
    q: str = "",
    periodo_id: int | None = None,
    materia_id: int | None = None,
    limit: int = 100,
    offset: int = 0,
    _=cualquiera,
):
    where, params = [], []
    if q:
        where.append(
            "(v.materia_codigo ILIKE %s OR v.materia ILIKE %s OR v.docente ILIKE %s "
            "OR v.aula ILIKE %s OR g.paralelo ILIKE %s)"
        )
        params += [f"%{q}%"] * 5
    if periodo_id is not None:
        where.append("g.periodo_id = %s")
        params.append(periodo_id)
    if materia_id is not None:
        where.append("g.materia_id = %s")
        params.append(materia_id)
    with connection() as conn, cursor(conn) as cur:
        return _listar_grupos(cur, "WHERE " + " AND ".join(where) if where else "", params, limit, offset)


@router.get("/api/grupos/{grupo_id}")
def ver_grupo(grupo_id: int, _=cualquiera):
    with connection() as conn, cursor(conn) as cur:
        filas = _listar_grupos(cur, "WHERE g.id = %s", [grupo_id], 1, 0)
        if not filas:
            raise ErrorApp(404, "NO_ENCONTRADO", "El grupo no existe")
        return filas[0]


@router.post("/api/grupos", status_code=201)
def crear_grupo(datos: GrupoIn, _=admin):
    with connection() as conn, cursor(conn) as cur:
        valores = datos.model_dump()
        _validar_grupo(cur, valores)
        return cur.execute(
            """INSERT INTO grupos
               (materia_id, periodo_id, docente_id, aula_id, paralelo, cupo_maximo)
               VALUES (%s, %s, %s, %s, %s, %s) RETURNING *""",
            (
                valores["materia_id"], valores["periodo_id"], valores["docente_id"],
                valores["aula_id"], valores["paralelo"], valores["cupo_maximo"],
            ),
        ).fetchone()


@router.put("/api/grupos/{grupo_id}")
def editar_grupo(grupo_id: int, datos: GrupoIn, _=admin):
    with connection() as conn, cursor(conn) as cur:
        actual = obtener_o_404(cur, "grupos", grupo_id)
        valores = datos.model_dump(exclude_unset=True)
        combinados = {**dict(actual), **valores}
        _validar_grupo(cur, combinados, grupo_id)
        actualizar(cur, "grupos", grupo_id, valores)
        return cur.execute("SELECT * FROM grupos WHERE id = %s", (grupo_id,)).fetchone()


@router.delete("/api/grupos/{grupo_id}")
def eliminar_grupo(grupo_id: int, _=admin):
    with connection() as conn, cursor(conn) as cur:
        obtener_o_404(cur, "grupos", grupo_id)
        if cur.execute(
            "SELECT 1 FROM inscripciones WHERE grupo_id = %s AND estado <> 'retirado' LIMIT 1",
            (grupo_id,),
        ).fetchone():
            raise ErrorApp(409, "REFERENCIA_INVALIDA", "No se puede eliminar: el grupo tiene inscripciones activas")
        cur.execute("DELETE FROM horarios WHERE grupo_id = %s", (grupo_id,))
        cur.execute("DELETE FROM grupos WHERE id = %s", (grupo_id,))
    return {"mensaje": "Grupo eliminado"}


@router.get("/api/grupos/{grupo_id}/horarios")
def listar_horarios(grupo_id: int, _=cualquiera):
    with connection() as conn, cursor(conn) as cur:
        obtener_o_404(cur, "grupos", grupo_id)
        filas = horarios_grupo(cur, grupo_id)
        return [
            {
                "id": f["id"],
                "dia_semana": f["dia_semana"],
                "hora_inicio": f["hora_inicio"].strftime("%H:%M"),
                "hora_fin": f["hora_fin"].strftime("%H:%M"),
            }
            for f in filas
        ]


def _validar_solape(cur, grupo: dict, dia: int, inicio, fin, excluir_id: int | None = None):
    conflicto = cur.execute(
        """SELECT h.id, g.id AS grupo_id, m.codigo, g.paralelo, h.dia_semana,
                  to_char(h.hora_inicio, 'HH24:MI') AS hora_inicio,
                  to_char(h.hora_fin, 'HH24:MI') AS hora_fin
             FROM horarios h JOIN grupos g ON g.id = h.grupo_id
             JOIN materias m ON m.id = g.materia_id
            WHERE h.dia_semana = %s
              AND h.hora_inicio < %s AND h.hora_fin > %s
              AND h.id IS DISTINCT FROM %s
              AND ( h.grupo_id = %s
                    OR (g.aula_id IS NOT NULL AND g.aula_id = %s AND g.periodo_id = %s)
                    OR (g.docente_id IS NOT NULL AND g.docente_id = %s AND g.periodo_id = %s)
                  )
            LIMIT 1""",
        (
            dia, fin, inicio, excluir_id, grupo["id"],
            grupo["aula_id"], grupo["periodo_id"],
            grupo["docente_id"], grupo["periodo_id"],
        ),
    ).fetchone()
    if conflicto:
        raise ErrorApp(
            409, "CHOQUE_DE_HORARIO",
            f"El bloque choca con {conflicto['codigo']} paralelo {conflicto['paralelo']} "
            f"(día {conflicto['dia_semana']}, {conflicto['hora_inicio']}-{conflicto['hora_fin']})",
        )


@router.post("/api/grupos/{grupo_id}/horarios", status_code=201)
def agregar_horario(grupo_id: int, datos: HorarioIn, _=admin):
    with connection() as conn, cursor(conn) as cur:
        grupo = obtener_o_404(cur, "grupos", grupo_id)
        _validar_solape(cur, grupo, datos.dia_semana, datos.hora_inicio, datos.hora_fin)
        return cur.execute(
            """INSERT INTO horarios (grupo_id, dia_semana, hora_inicio, hora_fin)
               VALUES (%s, %s, %s, %s) RETURNING id, grupo_id, dia_semana,
                     to_char(hora_inicio, 'HH24:MI') AS hora_inicio,
                     to_char(hora_fin, 'HH24:MI') AS hora_fin""",
            (grupo_id, datos.dia_semana, datos.hora_inicio, datos.hora_fin),
        ).fetchone()


@router.delete("/api/grupos/{grupo_id}/horarios/{horario_id}")
def eliminar_horario(grupo_id: int, horario_id: int, _=admin):
    with connection() as conn, cursor(conn) as cur:
        cur.execute("DELETE FROM horarios WHERE id = %s AND grupo_id = %s", (horario_id, grupo_id))
        if cur.rowcount == 0:
            raise ErrorApp(404, "NO_ENCONTRADO", "El bloque de horario no existe en este grupo")
    return {"mensaje": "Horario eliminado"}
