from datetime import date

from fastapi import APIRouter, Depends
from psycopg import Error as PsycopgError

from ..auxiliares import (
    choques_de_grupos,
    creditos_del_periodo,
    horarios_de_grupos,
    obtener_o_404,
    periodo_activo,
    periodo_abierto,
    prerrequisitos_faltantes,
    registrar_auditoria,
    validaciones_pre_inscripcion,
)
from ..config import settings
from ..db import connection, cursor
from ..schemas import AdminInscripcionIn, InscripcionIn
from ..seguridad import ErrorApp, estudiante_actual, requerir_rol

router = APIRouter(tags=["inscripciones"])
admin = Depends(requerir_rol("administrador"))

UNIQUE_INSCRIPCION = "inscripciones_estudiante_id_grupo_id_key"


def _insertar_o_reinscribir(conn, cur, estudiante_id: int, grupo_id: int):
    try:
        with conn.transaction():
            fila = cur.execute(
                """INSERT INTO inscripciones (estudiante_id, grupo_id)
                   VALUES (%s, %s) RETURNING id, estado""",
                (estudiante_id, grupo_id),
            ).fetchone()
        return fila["id"], "creada"
    except PsycopgError as exc:
        nombre = getattr(getattr(exc, "diag", None), "constraint_name", None)
        if getattr(exc, "sqlstate", None) != "23505" or nombre != UNIQUE_INSCRIPCION:
            raise
        anterior = cur.execute(
            """SELECT id, estado FROM inscripciones
                WHERE estudiante_id = %s AND grupo_id = %s""",
            (estudiante_id, grupo_id),
        ).fetchone()
        if anterior is None:
            raise
        if anterior["estado"] != "retirado":
            raise ErrorApp(409, "DUPLICADO", "El estudiante ya está inscrito en este grupo")
        with conn.transaction():
            fila = cur.execute(
                """UPDATE inscripciones
                      SET estado = 'inscrito', fecha_inscripcion = now()
                    WHERE id = %s RETURNING id, estado""",
                (anterior["id"],),
            ).fetchone()
        return fila["id"], "reinscrita"


def _inscribir(conn, cur, estudiante: dict, grupo_id: int):
    # Bloquea al estudiante para que dos inscripciones simultáneas no superen
    # el límite de créditos ni generen un choque de horario.
    cur.execute("SELECT id FROM estudiantes WHERE id = %s FOR UPDATE", (estudiante["id"],))
    validaciones_pre_inscripcion(cur, estudiante, {"grupo_id": grupo_id})
    id_inscripcion, accion = _insertar_o_reinscribir(conn, cur, estudiante["id"], grupo_id)
    registrar_auditoria(
        cur, estudiante["usuario_id"], "INSCRIPCION" if accion == "creada" else "REINSCRIPCION",
        "inscripciones", id_inscripcion,
        {"estudiante_id": estudiante["id"], "grupo_id": grupo_id},
    )
    return {
        "mensaje": "Inscripción registrada" if accion == "creada" else "Reinscripción registrada",
        "accion": accion,
        "inscripcion_id": id_inscripcion,
        "grupo_id": grupo_id,
    }


def _inscripcion_con_periodo(cur, inscripcion_id: int):
    return cur.execute(
        """SELECT i.*, p.fecha_fin, m.codigo AS materia_codigo, g.id AS grupo_id
             FROM inscripciones i
             JOIN grupos g ON g.id = i.grupo_id
             JOIN periodos_academicos p ON p.id = g.periodo_id
             JOIN materias m ON m.id = g.materia_id
            WHERE i.id = %s""",
        (inscripcion_id,),
    ).fetchone()


def _validar_retiro(fila) -> None:
    if fila is None:
        raise ErrorApp(404, "NO_ENCONTRADO", "La inscripción no existe")
    if fila["estado"] != "inscrito":
        raise ErrorApp(409, "ESTADO_INVALIDO", "La inscripción no está en estado inscrito")
    if fila["nota_final"] is not None:
        raise ErrorApp(409, "YA_CALIFICADA", "No puedes retirarte de una materia ya calificada")
    if fila["fecha_fin"] < date.today():
        raise ErrorApp(409, "PERIODO_FINALIZADO", "El periodo ya ha terminado")


@router.get("/api/admin/grupos/{grupo_id}/inscritos")
def inscritos_del_grupo(grupo_id: int, limit: int = 100, offset: int = 0, _=admin):
    with connection() as conn, cursor(conn) as cur:
        obtener_o_404(cur, "grupos", grupo_id)
        return cur.execute(
            """SELECT i.id AS inscripcion_id, i.estado, i.nota_final, i.fecha_inscripcion,
                      e.id AS estudiante_id, e.codigo, e.cedula,
                      e.nombres || ' ' || e.apellidos AS estudiante,
                      (i.estado = 'inscrito' AND i.nota_final IS NULL
                       AND p.fecha_fin >= CURRENT_DATE) AS puede_retirar
                 FROM inscripciones i
                 JOIN estudiantes e ON e.id = i.estudiante_id
                 JOIN grupos g ON g.id = i.grupo_id
                 JOIN periodos_academicos p ON p.id = g.periodo_id
                WHERE i.grupo_id = %s AND i.estado <> 'retirado'
                ORDER BY e.apellidos, e.nombres LIMIT %s OFFSET %s""",
            (grupo_id, limit, offset),
        ).fetchall()


@router.post("/api/admin/inscripciones", status_code=201)
def inscribir_admin(datos: AdminInscripcionIn, _=admin):
    with connection() as conn, cursor(conn) as cur:
        estudiante = obtener_o_404(cur, "estudiantes", datos.estudiante_id)
        obtener_o_404(cur, "grupos", datos.grupo_id)
        return _inscribir(conn, cur, estudiante, datos.grupo_id)


@router.patch("/api/admin/inscripciones/{inscripcion_id}/retirar")
def retirar_admin(inscripcion_id: int, usuario: dict = admin):
    with connection() as conn, cursor(conn) as cur:
        inscripcion = _inscripcion_con_periodo(cur, inscripcion_id)
        _validar_retiro(inscripcion)
        cur.execute(
            "UPDATE inscripciones SET estado = 'retirado' WHERE id = %s", (inscripcion_id,)
        )
        registrar_auditoria(
            cur, usuario["id"], "RETIRO_ADMIN", "inscripciones", inscripcion_id,
            {"estudiante_id": inscripcion["estudiante_id"], "grupo_id": inscripcion["grupo_id"]},
        )
    return {"mensaje": "Estudiante retirado del grupo"}


@router.get("/api/estudiante/resumen")
def resumen(est: dict = Depends(estudiante_actual)):
    with connection() as conn, cursor(conn) as cur:
        periodo = periodo_activo(cur)
        if periodo is None:
            return {
                "periodo": None,
                "inscripciones_abiertas": False,
                "mensaje": "No hay un periodo activo",
            }
        creditos = creditos_del_periodo(cur, est["id"], periodo["id"])
        materias = cur.execute(
            """SELECT COUNT(*) AS n FROM inscripciones i
                 JOIN grupos g ON g.id = i.grupo_id
                WHERE i.estudiante_id = %s AND g.periodo_id = %s AND i.estado <> 'retirado'""",
            (est["id"], periodo["id"]),
        ).fetchone()["n"]
        return {
            "periodo": dict(periodo),
            "inscripciones_abiertas": periodo_abierto(periodo),
            "fecha_inicio": str(periodo["inscripcion_inicio"]),
            "fecha_fin": str(periodo["inscripcion_fin"]),
            "creditos_inscritos": creditos,
            "max_creditos": settings.max_creditos,
            "materias_inscritas": materias,
        }


@router.get("/api/estudiante/oferta")
def oferta(
    semestre: int | None = None,
    q: str = "",
    est: dict = Depends(estudiante_actual),
):
    with connection() as conn, cursor(conn) as cur:
        periodo = periodo_activo(cur)
        if periodo is None:
            return []
        condiciones = ["pe.carrera_id = %s", "g.periodo_id = %s"]
        params = [est["carrera_id"], periodo["id"]]
        if semestre is not None:
            condiciones.append("pe.semestre = %s")
            params.append(semestre)
        if q:
            condiciones.append("(m.codigo ILIKE %s OR m.nombre ILIKE %s)")
            params += [f"%{q}%", f"%{q}%"]
        grupos = cur.execute(
            f"""SELECT g.id AS grupo_id, g.materia_id, g.paralelo, g.cupo_maximo,
                       v.materia_codigo, v.materia, v.creditos, v.docente, v.aula,
                       v.inscritos, v.cupos_disponibles, pe.semestre
                  FROM grupos g
                  JOIN v_grupos_cupos v ON v.grupo_id = g.id
                  JOIN plan_estudios pe ON pe.materia_id = g.materia_id
                  JOIN materias m ON m.id = g.materia_id
                 WHERE {' AND '.join(condiciones)}
                 ORDER BY pe.semestre, m.codigo, g.paralelo""",
            params,
        ).fetchall()
        if not grupos:
            return []

        ids = [g["grupo_id"] for g in grupos]
        horarios = horarios_de_grupos(cur, ids)
        inscritos_en = {
            fila["grupo_id"]
            for fila in cur.execute(
                """SELECT grupo_id FROM inscripciones
                    WHERE estudiante_id = %s AND estado <> 'retirado' AND grupo_id = ANY(%s)""",
                (est["id"], ids),
            ).fetchall()
        }
        materias_ids = list({g["materia_id"] for g in grupos})
        aprobadas = {
            fila["materia_id"]
            for fila in cur.execute(
                """SELECT DISTINCT g.materia_id FROM inscripciones i
                     JOIN grupos g ON g.id = i.grupo_id
                    WHERE i.estudiante_id = %s AND i.estado = 'aprobado'
                      AND g.materia_id = ANY(%s)""",
                (est["id"], materias_ids),
            ).fetchall()
        }
        faltantes_por_materia = {
            mid: prerrequisitos_faltantes(cur, est["id"], mid) for mid in materias_ids
        }
        choques_por_grupo = choques_de_grupos(
            cur, est["id"], periodo["id"],
            {g["grupo_id"]: horarios.get(g["grupo_id"], []) for g in grupos},
        )
        creditos_actuales = creditos_del_periodo(cur, est["id"], periodo["id"])
        abierto = periodo_abierto(periodo)
        activo = est["estado"] == "activo"

        resultado = []
        for g in grupos:
            bloques = horarios.get(g["grupo_id"], [])
            faltantes = faltantes_por_materia[g["materia_id"]]
            choques = choques_por_grupo[g["grupo_id"]]
            razones = []
            ya_inscrito = g["grupo_id"] in inscritos_en
            ya_aprobada = g["materia_id"] in aprobadas
            if not activo:
                razones.append("Tu estado no está activo")
            if not abierto:
                razones.append("Las inscripciones están cerradas")
            if ya_inscrito:
                razones.append("Ya estás inscrito en este grupo")
            if ya_aprobada:
                razones.append("Ya tienes aprobada esta materia")
            if faltantes:
                razones.append("Te faltan prerrequisitos")
            if choques:
                razones.append("Choque de horario")
            if g["cupos_disponibles"] <= 0:
                razones.append("No hay cupos disponibles")
            if creditos_actuales + g["creditos"] > settings.max_creditos:
                razones.append("Supera el límite de créditos")
            resultado.append(
                {
                    **{k: v for k, v in dict(g).items() if k != "materia_id"},
                    "materia_id": g["materia_id"],
                    "horarios": bloques,
                    "ya_inscrito": ya_inscrito,
                    "ya_aprobada": ya_aprobada,
                    "cumple_prerrequisitos": not faltantes,
                    "prerrequisitos_faltantes": faltantes,
                    "tiene_choque": bool(choques),
                    "choques": choques,
                    "razones": razones,
                    "puede_inscribirse": not razones,
                }
            )
        return resultado


@router.post("/api/estudiante/inscripciones", status_code=201)
def inscribirse(datos: InscripcionIn, est: dict = Depends(estudiante_actual)):
    with connection() as conn, cursor(conn) as cur:
        return _inscribir(conn, cur, est, datos.grupo_id)


@router.patch("/api/estudiante/inscripciones/{inscripcion_id}/retirar")
def retirarse(inscripcion_id: int, est: dict = Depends(estudiante_actual)):
    with connection() as conn, cursor(conn) as cur:
        fila = _inscripcion_con_periodo(cur, inscripcion_id)
        if fila is None:
            raise ErrorApp(404, "NO_ENCONTRADO", "La inscripción no existe")
        if fila["estudiante_id"] != est["id"]:
            raise ErrorApp(403, "PROHIBIDO", "Esta inscripción no te pertenece")
        _validar_retiro(fila)
        cur.execute(
            "UPDATE inscripciones SET estado = 'retirado' WHERE id = %s", (inscripcion_id,)
        )
        registrar_auditoria(
            cur, est["usuario_id"], "RETIRO", "inscripciones", inscripcion_id,
            {"grupo_id": fila["grupo_id"]},
        )
    return {"mensaje": f"Retirado de {fila['materia_codigo']}"}


@router.get("/api/estudiante/horario")
def mi_horario(est: dict = Depends(estudiante_actual)):
    with connection() as conn, cursor(conn) as cur:
        periodo = periodo_activo(cur)
        if periodo is None:
            return []
        filas = cur.execute(
            """SELECT h.id, h.dia_semana,
                      to_char(h.hora_inicio, 'HH24:MI') AS hora_inicio,
                      to_char(h.hora_fin, 'HH24:MI') AS hora_fin,
                      m.codigo AS materia_codigo, m.nombre AS materia,
                      g.paralelo, a.nombre AS aula,
                      d.nombres || ' ' || d.apellidos AS docente
                 FROM inscripciones i
                 JOIN grupos g ON g.id = i.grupo_id
                 JOIN horarios h ON h.grupo_id = g.id
                 JOIN materias m ON m.id = g.materia_id
                 LEFT JOIN aulas a ON a.id = g.aula_id
                 LEFT JOIN docentes d ON d.id = g.docente_id
                WHERE i.estudiante_id = %s AND g.periodo_id = %s AND i.estado <> 'retirado'
                ORDER BY h.dia_semana, h.hora_inicio""",
            (est["id"], periodo["id"]),
        ).fetchall()
    return [dict(f) for f in filas]


@router.get("/api/estudiante/inscripciones")
def mis_inscripciones(est: dict = Depends(estudiante_actual)):
    with connection() as conn, cursor(conn) as cur:
        periodo = periodo_activo(cur)
        if periodo is None:
            return []
        filas = cur.execute(
            """SELECT i.id AS inscripcion_id, i.estado, i.nota_final, i.fecha_inscripcion,
                      m.codigo AS materia_codigo, m.nombre AS materia, m.creditos,
                      g.paralelo, g.id AS grupo_id,
                      d.nombres || ' ' || d.apellidos AS docente,
                      p.nombre AS periodo,
                      (i.estado = 'inscrito' AND i.nota_final IS NULL
                       AND p.fecha_fin >= CURRENT_DATE) AS puede_retirar
                 FROM inscripciones i
                 JOIN grupos g ON g.id = i.grupo_id
                 JOIN materias m ON m.id = g.materia_id
                 JOIN periodos_academicos p ON p.id = g.periodo_id
                 LEFT JOIN docentes d ON d.id = g.docente_id
                WHERE i.estudiante_id = %s AND g.periodo_id = %s
                ORDER BY m.codigo""",
            (est["id"], periodo["id"]),
        ).fetchall()
    return [dict(f) for f in filas]


@router.get("/api/estudiante/historial")
def historial(est: dict = Depends(estudiante_actual)):
    with connection() as conn, cursor(conn) as cur:
        filas = cur.execute(
            """SELECT periodo, inscripcion_id, materia_codigo, materia, creditos,
                      paralelo, estado, nota_final, fecha_inscripcion
                 FROM v_inscripciones_detalle
                WHERE estudiante_id = %s
                ORDER BY fecha_inscripcion DESC""",
            (est["id"],),
        ).fetchall()
        total_plan = cur.execute(
            """SELECT COALESCE(SUM(m.creditos), 0) AS total
                 FROM plan_estudios pe JOIN materias m ON m.id = pe.materia_id
                WHERE pe.carrera_id = %s""",
            (est["carrera_id"],),
        ).fetchone()["total"]

    por_periodo = {}
    for fila in filas:
        por_periodo.setdefault(fila["periodo"], []).append(
            {k: (str(v) if k == "fecha_inscripcion" else v) for k, v in dict(fila).items() if k != "periodo"}
        )

    calificadas = [
        f for f in filas
        if f["nota_final"] is not None and f["estado"] in ("aprobado", "reprobado")
    ]
    promedio = (
        round(sum(float(f["nota_final"]) for f in calificadas) / len(calificadas), 2)
        if calificadas else None
    )
    aprobados = [f for f in filas if f["estado"] == "aprobado"]
    creditos_aprobados = sum(f["creditos"] for f in aprobados)
    return {
        "periodos": [
            {"periodo": nombre, "inscripciones": items} for nombre, items in por_periodo.items()
        ],
        "promedio": promedio,
        "creditos_aprobados": creditos_aprobados,
        "creditos_plan": total_plan,
        "avance": round(creditos_aprobados / total_plan, 4) if total_plan else 0,
    }
