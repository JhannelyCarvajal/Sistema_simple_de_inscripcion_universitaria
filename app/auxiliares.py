from datetime import date

from psycopg import sql

from .config import settings
from .seguridad import ErrorApp

ACTIVAS = ("inscrito", "aprobado", "reprobado")


def obtener_o_404(cur, tabla: str, registro_id: int):
    fila = cur.execute(
        sql.SQL("SELECT * FROM {} WHERE id = %s").format(sql.Identifier(tabla)),
        (registro_id,),
    ).fetchone()
    if fila is None:
        raise ErrorApp(404, "NO_ENCONTRADO", f"No existe el registro {registro_id} en {tabla}")
    return fila


def actualizar(cur, tabla: str, registro_id: int, valores: dict) -> None:
    campos = {k: v for k, v in valores.items() if v is not None}
    if not campos:
        return
    expresiones = [
        sql.SQL("{} = %s").format(sql.Identifier(k)) for k in campos
    ]
    consulta = sql.SQL("UPDATE {} SET {} WHERE id = %s").format(
        sql.Identifier(tabla), sql.SQL(", ").join(expresiones)
    )
    cur.execute(consulta, (*campos.values(), registro_id))


def registrar_auditoria(cur, usuario_id, accion: str, tabla: str, registro_id, detalles: dict | None = None):
    import json

    cur.execute(
        """INSERT INTO auditoria (usuario_id, accion, tabla, registro_id, detalles)
           VALUES (%s, %s, %s, %s, %s::jsonb)""",
        (usuario_id, accion, tabla, registro_id, json.dumps(detalles or {}, ensure_ascii=False)),
    )


def choques_de_grupos(cur, estudiante_id: int, periodo_id: int, bloques_por_grupo: dict) -> dict:
    """Versión optimizada: una sola consulta para todos los grupos de la oferta."""
    existentes = cur.execute(
        """SELECT h.dia_semana, h.hora_inicio, h.hora_fin,
                  m.codigo AS materia_codigo, g.paralelo
             FROM inscripciones i
             JOIN grupos g ON g.id = i.grupo_id
             JOIN materias m ON m.id = g.materia_id
             JOIN horarios h ON h.grupo_id = g.id
            WHERE i.estudiante_id = %s AND g.periodo_id = %s AND i.estado <> 'retirado'""",
        (estudiante_id, periodo_id),
    ).fetchall()
    resultado = {}
    for grupo_id, bloques in bloques_por_grupo.items():
        choques = []
        for nuevo in bloques:
            for e in existentes:
                actual = {
                    "dia_semana": e["dia_semana"],
                    "hora_inicio": e["hora_inicio"].strftime("%H:%M"),
                    "hora_fin": e["hora_fin"].strftime("%H:%M"),
                }
                if se_solapan(nuevo, actual):
                    choques.append({
                        "materia": e["materia_codigo"],
                        "paralelo": e["paralelo"],
                        "dia_semana": e["dia_semana"],
                        "hora_inicio": actual["hora_inicio"],
                        "hora_fin": actual["hora_fin"],
                    })
        resultado[grupo_id] = choques
    return resultado


def periodo_activo(cur):
    return cur.execute(
        "SELECT * FROM periodos_academicos WHERE activo = true ORDER BY id LIMIT 1"
    ).fetchone()


def periodo_abierto(periodo, hoy: date | None = None) -> bool:
    if periodo is None:
        return False
    hoy = hoy or date.today()
    return periodo["inscripcion_inicio"] <= hoy <= periodo["inscripcion_fin"]


def horarios_grupo(cur, grupo_id: int):
    return cur.execute(
        """SELECT id, dia_semana, hora_inicio, hora_fin
             FROM horarios WHERE grupo_id = %s
            ORDER BY dia_semana, hora_inicio""",
        (grupo_id,),
    ).fetchall()


def horarios_de_grupos(cur, grupo_ids: list[int]) -> dict:
    if not grupo_ids:
        return {}
    filas = cur.execute(
        """SELECT grupo_id, id, dia_semana, hora_inicio, hora_fin
             FROM horarios WHERE grupo_id = ANY(%s)
            ORDER BY dia_semana, hora_inicio""",
        (grupo_ids,),
    ).fetchall()
    resultado: dict[int, list] = {}
    for fila in filas:
        resultado.setdefault(fila["grupo_id"], []).append(
            {
                "id": fila["id"],
                "dia_semana": fila["dia_semana"],
                "hora_inicio": fila["hora_inicio"].strftime("%H:%M"),
                "hora_fin": fila["hora_fin"].strftime("%H:%M"),
            }
        )
    return resultado


def se_solapan(a: dict, b: dict) -> bool:
    return (
        a["dia_semana"] == b["dia_semana"]
        and a["hora_inicio"] < b["hora_fin"]
        and b["hora_inicio"] < a["hora_fin"]
    )


def choque_con_inscripciones(cur, estudiante_id: int, periodo_id: int, nuevos: list[dict]) -> list[dict]:
    if not nuevos:
        return []
    existentes = cur.execute(
        """SELECT h.grupo_id, h.id, h.dia_semana, h.hora_inicio, h.hora_fin,
                  m.codigo AS materia_codigo, g.paralelo
             FROM inscripciones i
             JOIN grupos g ON g.id = i.grupo_id
             JOIN materias m ON m.id = g.materia_id
             JOIN horarios h ON h.grupo_id = g.id
            WHERE i.estudiante_id = %s AND g.periodo_id = %s AND i.estado <> 'retirado'""",
        (estudiante_id, periodo_id),
    ).fetchall()
    choques = []
    for nuevo in nuevos:
        for e in existentes:
            actual = {
                "dia_semana": e["dia_semana"],
                "hora_inicio": e["hora_inicio"].strftime("%H:%M"),
                "hora_fin": e["hora_fin"].strftime("%H:%M"),
            }
            if se_solapan(nuevo, actual):
                choques.append({
                    "materia": e["materia_codigo"],
                    "paralelo": e["paralelo"],
                    "dia_semana": e["dia_semana"],
                    "hora_inicio": actual["hora_inicio"],
                    "hora_fin": actual["hora_fin"],
                })
    return choques


def creditos_del_periodo(cur, estudiante_id: int, periodo_id: int) -> int:
    fila = cur.execute(
        """SELECT COALESCE(SUM(m.creditos), 0) AS total
             FROM inscripciones i
             JOIN grupos g ON g.id = i.grupo_id
             JOIN materias m ON m.id = g.materia_id
            WHERE i.estudiante_id = %s AND g.periodo_id = %s AND i.estado <> 'retirado'""",
        (estudiante_id, periodo_id),
    ).fetchone()
    return int(fila["total"])


def materia_en_plan(cur, carrera_id: int, materia_id: int) -> bool:
    return cur.execute(
        "SELECT 1 FROM plan_estudios WHERE carrera_id = %s AND materia_id = %s",
        (carrera_id, materia_id),
    ).fetchone() is not None


def materia_aprobada(cur, estudiante_id: int, materia_id: int) -> bool:
    return cur.execute(
        """SELECT 1 FROM inscripciones i
             JOIN grupos g ON g.id = i.grupo_id
            WHERE i.estudiante_id = %s AND g.materia_id = %s
              AND i.estado = 'aprobado' LIMIT 1""",
        (estudiante_id, materia_id),
    ).fetchone() is not None


def prerrequisitos_faltantes(cur, estudiante_id: int, materia_id: int) -> list[dict]:
    filas = cur.execute(
        """SELECT pr.prerrequisito_id AS id, m.codigo, m.nombre
             FROM prerrequisitos pr
             JOIN materias m ON m.id = pr.prerrequisito_id
            WHERE pr.materia_id = %s
              AND NOT EXISTS (
                    SELECT 1 FROM inscripciones i
                      JOIN grupos g ON g.id = i.grupo_id
                     WHERE i.estudiante_id = %s AND g.materia_id = pr.prerrequisito_id
                       AND i.estado = 'aprobado')""",
        (materia_id, estudiante_id),
    ).fetchall()
    return [dict(f) for f in filas]


def validaciones_pre_inscripcion(cur, estudiante: dict, grupo: dict):
    """Devuelve (grupo_completo, choques, faltantes) o lanza ErrorApp."""
    completo = cur.execute(
        """SELECT g.*, m.codigo AS materia_codigo, m.nombre AS materia_nombre,
                  m.creditos, p.nombre AS periodo, p.inscripcion_inicio,
                  p.inscripcion_fin, p.fecha_inicio, p.fecha_fin
             FROM grupos g
             JOIN materias m ON m.id = g.materia_id
             JOIN periodos_academicos p ON p.id = g.periodo_id
            WHERE g.id = %s""",
        (grupo["grupo_id"] if "grupo_id" in grupo.keys() else grupo["id"],),
    ).fetchone()
    if completo is None:
        raise ErrorApp(404, "NO_ENCONTRADO", "El grupo no existe")

    if estudiante["estado"] != "activo":
        raise ErrorApp(409, "ESTUDIANTE_INACTIVO", "El estudiante no está activo")

    if cur.execute(
        """SELECT 1 FROM inscripciones
            WHERE estudiante_id = %s AND grupo_id = %s AND estado <> 'retirado' LIMIT 1""",
        (estudiante["id"], completo["id"]),
    ).fetchone():
        raise ErrorApp(409, "DUPLICADO", "Ya estás inscrito en este grupo")

    if cur.execute(
        """SELECT 1 FROM inscripciones i
             JOIN grupos g ON g.id = i.grupo_id
            WHERE i.estudiante_id = %s AND g.materia_id = %s
              AND g.periodo_id = %s AND i.estado <> 'retirado' LIMIT 1""",
        (estudiante["id"], completo["materia_id"], completo["periodo_id"]),
    ).fetchone():
        raise ErrorApp(409, "MATERIA_REPETIDA", "Ya estás inscrito en esta materia en este periodo")

    if not materia_en_plan(cur, estudiante["carrera_id"], completo["materia_id"]):
        raise ErrorApp(422, "FUERA_DEL_PLAN", "La materia no pertenece al plan de estudios de tu carrera")

    if materia_aprobada(cur, estudiante["id"], completo["materia_id"]):
        raise ErrorApp(409, "MATERIA_APROBADA", "Ya tienes aprobada esta materia")

    horarios = horarios_grupo(cur, completo["id"])
    horarios_dict = [
        {
            "dia_semana": h["dia_semana"],
            "hora_inicio": h["hora_inicio"].strftime("%H:%M"),
            "hora_fin": h["hora_fin"].strftime("%H:%M"),
        }
        for h in horarios
    ]
    choques = choque_con_inscripciones(
        cur, estudiante["id"], completo["periodo_id"], horarios_dict
    )
    if choques:
        raise ErrorApp(409, "CHOQUE_DE_HORARIO", "El grupo choca con el horario de otra materia inscrita")

    creditos = creditos_del_periodo(cur, estudiante["id"], completo["periodo_id"])
    if creditos + completo["creditos"] > settings.max_creditos:
        raise ErrorApp(
            409,
            "LIMITE_CREDITOS",
            f"Superarías el límite de {settings.max_creditos} créditos por periodo",
        )

    faltantes = prerrequisitos_faltantes(cur, estudiante["id"], completo["materia_id"])
    return completo, choques, faltantes
