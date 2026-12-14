from fastapi import APIRouter, Depends

from ..auxiliares import actualizar, obtener_o_404
from ..db import connection, cursor
from ..schemas import CarreraIn, FacultadIn, MateriaIn, PlanIn, PrerrequisitoIn
from ..seguridad import ErrorApp, requerir_rol, usuario_actual

router = APIRouter(tags=["estructura académica"])
admin = Depends(requerir_rol("administrador"))
cualquiera = Depends(usuario_actual)


@router.get("/api/facultades")
def listar_facultades(q: str = "", limit: int = 100, offset: int = 0, _=cualquiera):
    with connection() as conn, cursor(conn) as cur:
        return cur.execute(
            """SELECT * FROM facultades
                WHERE %s = '' OR nombre ILIKE %s
                ORDER BY nombre LIMIT %s OFFSET %s""",
            (q, f"%{q}%", limit, offset),
        ).fetchall()


@router.post("/api/facultades", status_code=201)
def crear_facultad(datos: FacultadIn, _=admin):
    with connection() as conn, cursor(conn) as cur:
        fila = cur.execute(
            "INSERT INTO facultades (nombre) VALUES (%s) RETURNING *", (datos.nombre,)
        ).fetchone()
    return fila


@router.put("/api/facultades/{facultad_id}")
def editar_facultad(facultad_id: int, datos: FacultadIn, _=admin):
    with connection() as conn, cursor(conn) as cur:
        obtener_o_404(cur, "facultades", facultad_id)
        actualizar(cur, "facultades", facultad_id, datos.model_dump(exclude_unset=True))
        return cur.execute("SELECT * FROM facultades WHERE id = %s", (facultad_id,)).fetchone()


@router.delete("/api/facultades/{facultad_id}")
def eliminar_facultad(facultad_id: int, _=admin):
    with connection() as conn, cursor(conn) as cur:
        obtener_o_404(cur, "facultades", facultad_id)
        if cur.execute(
            "SELECT 1 FROM carreras WHERE facultad_id = %s LIMIT 1", (facultad_id,)
        ).fetchone():
            raise ErrorApp(409, "REFERENCIA_INVALIDA", "No se puede eliminar: la facultad tiene carreras")
        cur.execute("DELETE FROM facultades WHERE id = %s", (facultad_id,))
    return {"mensaje": "Facultad eliminada"}


@router.get("/api/carreras")
def listar_carreras(q: str = "", limit: int = 100, offset: int = 0, _=cualquiera):
    with connection() as conn, cursor(conn) as cur:
        return cur.execute(
            """SELECT c.*, f.nombre AS facultad
                 FROM carreras c JOIN facultades f ON f.id = c.facultad_id
                WHERE %s = '' OR c.nombre ILIKE %s OR f.nombre ILIKE %s
                ORDER BY c.nombre LIMIT %s OFFSET %s""",
            (q, f"%{q}%", f"%{q}%", limit, offset),
        ).fetchall()


@router.post("/api/carreras", status_code=201)
def crear_carrera(datos: CarreraIn, _=admin):
    with connection() as conn, cursor(conn) as cur:
        fila = cur.execute(
            """INSERT INTO carreras (facultad_id, nombre, duracion_semestres)
               VALUES (%s, %s, %s) RETURNING *""",
            (datos.facultad_id, datos.nombre, datos.duracion_semestres),
        ).fetchone()
    return fila


@router.put("/api/carreras/{carrera_id}")
def editar_carrera(carrera_id: int, datos: CarreraIn, _=admin):
    with connection() as conn, cursor(conn) as cur:
        obtener_o_404(cur, "carreras", carrera_id)
        actualizar(cur, "carreras", carrera_id, datos.model_dump(exclude_unset=True))
        return cur.execute("SELECT * FROM carreras WHERE id = %s", (carrera_id,)).fetchone()


@router.delete("/api/carreras/{carrera_id}")
def eliminar_carrera(carrera_id: int, _=admin):
    with connection() as conn, cursor(conn) as cur:
        obtener_o_404(cur, "carreras", carrera_id)
        if cur.execute(
            "SELECT 1 FROM estudiantes WHERE carrera_id = %s LIMIT 1", (carrera_id,)
        ).fetchone():
            raise ErrorApp(409, "REFERENCIA_INVALIDA", "No se puede eliminar: hay estudiantes en la carrera")
        cur.execute("DELETE FROM plan_estudios WHERE carrera_id = %s", (carrera_id,))
        cur.execute("DELETE FROM carreras WHERE id = %s", (carrera_id,))
    return {"mensaje": "Carrera eliminada"}


@router.get("/api/materias")
def listar_materias(q: str = "", limit: int = 200, offset: int = 0, _=cualquiera):
    with connection() as conn, cursor(conn) as cur:
        return cur.execute(
            """SELECT * FROM materias
                WHERE %s = '' OR codigo ILIKE %s OR nombre ILIKE %s
                ORDER BY codigo LIMIT %s OFFSET %s""",
            (q, f"%{q}%", f"%{q}%", limit, offset),
        ).fetchall()


@router.post("/api/materias", status_code=201)
def crear_materia(datos: MateriaIn, _=admin):
    with connection() as conn, cursor(conn) as cur:
        return cur.execute(
            "INSERT INTO materias (codigo, nombre, creditos) VALUES (%s, %s, %s) RETURNING *",
            (datos.codigo, datos.nombre, datos.creditos),
        ).fetchone()


@router.put("/api/materias/{materia_id}")
def editar_materia(materia_id: int, datos: MateriaIn, _=admin):
    with connection() as conn, cursor(conn) as cur:
        obtener_o_404(cur, "materias", materia_id)
        actualizar(cur, "materias", materia_id, datos.model_dump(exclude_unset=True))
        return cur.execute("SELECT * FROM materias WHERE id = %s", (materia_id,)).fetchone()


@router.delete("/api/materias/{materia_id}")
def eliminar_materia(materia_id: int, _=admin):
    with connection() as conn, cursor(conn) as cur:
        obtener_o_404(cur, "materias", materia_id)
        if cur.execute(
            "SELECT 1 FROM grupos WHERE materia_id = %s LIMIT 1", (materia_id,)
        ).fetchone():
            raise ErrorApp(409, "REFERENCIA_INVALIDA", "No se puede eliminar: la materia tiene grupos")
        if cur.execute(
            "SELECT 1 FROM plan_estudios WHERE materia_id = %s LIMIT 1", (materia_id,)
        ).fetchone():
            raise ErrorApp(409, "REFERENCIA_INVALIDA", "No se puede eliminar: la materia está en un plan de estudios")
        cur.execute("DELETE FROM materias WHERE id = %s", (materia_id,))
    return {"mensaje": "Materia eliminada"}


@router.get("/api/carreras/{carrera_id}/plan")
def ver_plan(carrera_id: int, _=cualquiera):
    with connection() as conn, cursor(conn) as cur:
        obtener_o_404(cur, "carreras", carrera_id)
        filas = cur.execute(
            """SELECT pe.semestre, m.id, m.codigo, m.nombre, m.creditos
                 FROM plan_estudios pe JOIN materias m ON m.id = pe.materia_id
                WHERE pe.carrera_id = %s
                ORDER BY pe.semestre, m.codigo""",
            (carrera_id,),
        ).fetchall()
    grupos = {}
    for fila in filas:
        grupos.setdefault(fila["semestre"], []).append(dict(fila))
    return [
        {"semestre": semestre, "materias": materias}
        for semestre, materias in sorted(grupos.items())
    ]


@router.post("/api/carreras/{carrera_id}/plan", status_code=201)
def agregar_al_plan(carrera_id: int, datos: PlanIn, _=admin):
    with connection() as conn, cursor(conn) as cur:
        obtener_o_404(cur, "carreras", carrera_id)
        obtener_o_404(cur, "materias", datos.materia_id)
        cur.execute(
            "INSERT INTO plan_estudios (carrera_id, materia_id, semestre) VALUES (%s, %s, %s)",
            (carrera_id, datos.materia_id, datos.semestre),
        )
    return {"mensaje": "Materia agregada al plan", "carrera_id": carrera_id, **datos.model_dump()}


@router.delete("/api/carreras/{carrera_id}/plan/{materia_id}")
def quitar_del_plan(carrera_id: int, materia_id: int, _=admin):
    with connection() as conn, cursor(conn) as cur:
        cur.execute(
            "DELETE FROM plan_estudios WHERE carrera_id = %s AND materia_id = %s",
            (carrera_id, materia_id),
        )
        if cur.rowcount == 0:
            raise ErrorApp(404, "NO_ENCONTRADO", "La materia no está en el plan de esta carrera")
    return {"mensaje": "Materia quitada del plan"}


@router.get("/api/materias/{materia_id}/prerrequisitos")
def listar_prerrequisitos(materia_id: int, _=cualquiera):
    with connection() as conn, cursor(conn) as cur:
        obtener_o_404(cur, "materias", materia_id)
        return cur.execute(
            """SELECT m.id, m.codigo, m.nombre, m.creditos
                 FROM prerrequisitos pr JOIN materias m ON m.id = pr.prerrequisito_id
                WHERE pr.materia_id = %s ORDER BY m.codigo""",
            (materia_id,),
        ).fetchall()


@router.post("/api/materias/{materia_id}/prerrequisitos", status_code=201)
def agregar_prerrequisito(materia_id: int, datos: PrerrequisitoIn, _=admin):
    if materia_id == datos.prerrequisito_id:
        raise ErrorApp(422, "DATO_INVALIDO", "Una materia no puede ser prerrequisito de sí misma")
    with connection() as conn, cursor(conn) as cur:
        obtener_o_404(cur, "materias", materia_id)
        obtener_o_404(cur, "materias", datos.prerrequisito_id)
        ciclo = cur.execute(
            """WITH RECURSIVE cadena(id) AS (
                    SELECT prerrequisito_id FROM prerrequisitos WHERE materia_id = %s
                    UNION
                    SELECT pr.prerrequisito_id
                      FROM prerrequisitos pr JOIN cadena c ON pr.materia_id = c.id
               )
               SELECT 1 FROM cadena WHERE id = %s LIMIT 1""",
            (datos.prerrequisito_id, materia_id),
        ).fetchone()
        if ciclo:
            raise ErrorApp(409, "CICLO_PRERREQUISITOS", "Esa relación crearía un ciclo de prerrequisitos")
        cur.execute(
            "INSERT INTO prerrequisitos (materia_id, prerrequisito_id) VALUES (%s, %s)",
            (materia_id, datos.prerrequisito_id),
        )
    return {"mensaje": "Prerrequisito agregado"}


@router.delete("/api/materias/{materia_id}/prerrequisitos/{prerrequisito_id}")
def quitar_prerrequisito(materia_id: int, prerrequisito_id: int, _=admin):
    with connection() as conn, cursor(conn) as cur:
        cur.execute(
            "DELETE FROM prerrequisitos WHERE materia_id = %s AND prerrequisito_id = %s",
            (materia_id, prerrequisito_id),
        )
        if cur.rowcount == 0:
            raise ErrorApp(404, "NO_ENCONTRADO", "Ese prerrequisito no existe")
    return {"mensaje": "Prerrequisito eliminado"}
