import secrets

from fastapi import APIRouter, Depends

from ..auxiliares import actualizar, obtener_o_404, registrar_auditoria
from ..db import connection, cursor
from ..schemas import (
    DocenteIn,
    DocenteUpdate,
    EstadoIn,
    EstudianteIn,
    EstudianteUpdate,
    ResetPasswordIn,
)
from ..seguridad import ErrorApp, hash_password, requerir_rol

router = APIRouter(tags=["estudiantes, docentes y usuarios"])
admin = Depends(requerir_rol("administrador"))


def _temporal() -> str:
    return secrets.token_urlsafe(9)


@router.get("/api/estudiantes")
def listar_estudiantes(q: str = "", estado: str | None = None, limit: int = 100, offset: int = 0, _=admin):
    condiciones, params = [], []
    if q:
        condiciones.append(
            "(e.nombres ILIKE %s OR e.apellidos ILIKE %s OR e.cedula ILIKE %s "
            "OR e.codigo ILIKE %s OR u.email ILIKE %s)"
        )
        params += [f"%{q}%"] * 5
    if estado:
        condiciones.append("e.estado = %s")
        params.append(estado)
    where = "WHERE " + " AND ".join(condiciones) if condiciones else ""
    with connection() as conn, cursor(conn) as cur:
        return cur.execute(
            f"""SELECT e.*, u.email, u.activo AS usuario_activo, c.nombre AS carrera
                  FROM estudiantes e
                  JOIN usuarios u ON u.id = e.usuario_id
                  JOIN carreras c ON c.id = e.carrera_id
                  {where}
                 ORDER BY e.apellidos, e.nombres LIMIT %s OFFSET %s""",
            (*params, limit, offset),
        ).fetchall()


@router.get("/api/estudiantes/{estudiante_id}")
def ver_estudiante(estudiante_id: int, _=admin):
    with connection() as conn, cursor(conn) as cur:
        fila = cur.execute(
            """SELECT e.*, u.email, u.activo AS usuario_activo, c.nombre AS carrera
                 FROM estudiantes e JOIN usuarios u ON u.id = e.usuario_id
                 JOIN carreras c ON c.id = e.carrera_id WHERE e.id = %s""",
            (estudiante_id,),
        ).fetchone()
    if fila is None:
        raise ErrorApp(404, "NO_ENCONTRADO", "El estudiante no existe")
    return fila


@router.post("/api/estudiantes", status_code=201)
def crear_estudiante(datos: EstudianteIn, _=admin):
    clave = datos.password or _temporal()
    with connection() as conn, cursor(conn) as cur:
        obtener_o_404(cur, "carreras", datos.carrera_id)
        with conn.transaction():
            usuario = cur.execute(
                """INSERT INTO usuarios (rol_id, email, password_hash)
                   VALUES ((SELECT id FROM roles WHERE nombre = 'estudiante'), %s, %s)
                   RETURNING id""",
                (datos.email, hash_password(clave)),
            ).fetchone()
            estudiante = cur.execute(
                """INSERT INTO estudiantes
                   (usuario_id, carrera_id, codigo, cedula, nombres, apellidos, telefono, fecha_nacimiento)
                   VALUES (%s, %s, %s, %s, %s, %s, %s, %s) RETURNING *""",
                (
                    usuario["id"], datos.carrera_id, datos.codigo, datos.cedula,
                    datos.nombres, datos.apellidos, datos.telefono, datos.fecha_nacimiento,
                ),
            ).fetchone()
    return {**dict(estudiante), "email": datos.email, "password_temporal": clave}


@router.put("/api/estudiantes/{estudiante_id}")
def editar_estudiante(estudiante_id: int, datos: EstudianteUpdate, _=admin):
    with connection() as conn, cursor(conn) as cur:
        estudiante = obtener_o_404(cur, "estudiantes", estudiante_id)
        actualizar(cur, "estudiantes", estudiante_id, datos.model_dump(exclude_unset=True))
        return cur.execute(
            """SELECT e.*, u.email, u.activo AS usuario_activo, c.nombre AS carrera
                 FROM estudiantes e JOIN usuarios u ON u.id = e.usuario_id
                 JOIN carreras c ON c.id = e.carrera_id WHERE e.id = %s""",
            (estudiante_id,),
        ).fetchone()


@router.patch("/api/estudiantes/{estudiante_id}/estado")
def cambiar_estado_estudiante(estudiante_id: int, datos: EstadoIn, usuario: dict = admin):
    with connection() as conn, cursor(conn) as cur:
        estudiante = obtener_o_404(cur, "estudiantes", estudiante_id)
        with conn.transaction():
            cur.execute(
                "UPDATE estudiantes SET estado = %s WHERE id = %s",
                (datos.estado, estudiante_id),
            )
            cur.execute(
                "UPDATE usuarios SET activo = %s WHERE id = %s",
                (datos.estado == "activo", estudiante["usuario_id"]),
            )
            registrar_auditoria(
                cur, usuario["id"], "CAMBIO_ESTADO", "estudiantes", estudiante_id,
                {"estado_nuevo": datos.estado},
            )
    return {"mensaje": f"Estado cambiado a {datos.estado}", "estado": datos.estado}


@router.get("/api/docentes")
def listar_docentes(q: str = "", limit: int = 100, offset: int = 0, _=admin):
    where, params = "", []
    if q:
        where = "WHERE (d.nombres ILIKE %s OR d.apellidos ILIKE %s OR d.cedula ILIKE %s OR u.email ILIKE %s)"
        params = [f"%{q}%"] * 4
    with connection() as conn, cursor(conn) as cur:
        return cur.execute(
            f"""SELECT d.*, u.email, u.activo AS usuario_activo
                  FROM docentes d JOIN usuarios u ON u.id = d.usuario_id
                  {where} ORDER BY d.apellidos, d.nombres LIMIT %s OFFSET %s""",
            (*params, limit, offset),
        ).fetchall()


@router.get("/api/docentes/{docente_id}")
def ver_docente(docente_id: int, _=admin):
    with connection() as conn, cursor(conn) as cur:
        fila = cur.execute(
            """SELECT d.*, u.email, u.activo AS usuario_activo FROM docentes d
                 JOIN usuarios u ON u.id = d.usuario_id WHERE d.id = %s""",
            (docente_id,),
        ).fetchone()
    if fila is None:
        raise ErrorApp(404, "NO_ENCONTRADO", "El docente no existe")
    return fila


@router.post("/api/docentes", status_code=201)
def crear_docente(datos: DocenteIn, _=admin):
    clave = datos.password or _temporal()
    with connection() as conn, cursor(conn) as cur:
        with conn.transaction():
            usuario = cur.execute(
                """INSERT INTO usuarios (rol_id, email, password_hash)
                   VALUES ((SELECT id FROM roles WHERE nombre = 'docente'), %s, %s)
                   RETURNING id""",
                (datos.email, hash_password(clave)),
            ).fetchone()
            docente = cur.execute(
                """INSERT INTO docentes (usuario_id, cedula, nombres, apellidos, especialidad)
                   VALUES (%s, %s, %s, %s, %s) RETURNING *""",
                (
                    usuario["id"], datos.cedula, datos.nombres, datos.apellidos,
                    datos.especialidad,
                ),
            ).fetchone()
    return {**dict(docente), "email": datos.email, "password_temporal": clave}


@router.put("/api/docentes/{docente_id}")
def editar_docente(docente_id: int, datos: DocenteUpdate, _=admin):
    with connection() as conn, cursor(conn) as cur:
        obtener_o_404(cur, "docentes", docente_id)
        actualizar(cur, "docentes", docente_id, datos.model_dump(exclude_unset=True))
        return cur.execute(
            """SELECT d.*, u.email, u.activo AS usuario_activo FROM docentes d
                 JOIN usuarios u ON u.id = d.usuario_id WHERE d.id = %s""",
            (docente_id,),
        ).fetchone()


@router.patch("/api/docentes/{docente_id}/estado")
def cambiar_estado_docente(docente_id: int, datos: EstadoIn, _=admin):
    if datos.estado == "egresado":
        raise ErrorApp(422, "DATO_INVALIDO", "El estado 'egresado' solo aplica a estudiantes")
    with connection() as conn, cursor(conn) as cur:
        docente = obtener_o_404(cur, "docentes", docente_id)
        cur.execute(
            "UPDATE usuarios SET activo = %s WHERE id = %s",
            (datos.estado == "activo", docente["usuario_id"]),
        )
    return {"mensaje": f"Estado cambiado a {datos.estado}"}


@router.post("/api/usuarios/{usuario_id}/reset-password")
def reset_password(usuario_id: int, datos: ResetPasswordIn | None = None, usuario: dict = admin):
    clave = datos.nueva if datos else _temporal()
    with connection() as conn, cursor(conn) as cur:
        obtener_o_404(cur, "usuarios", usuario_id)
        cur.execute(
            "UPDATE usuarios SET password_hash = %s WHERE id = %s",
            (hash_password(clave), usuario_id),
        )
        registrar_auditoria(
            cur, usuario["id"], "RESET_PASSWORD", "usuarios", usuario_id,
            {"temporal": datos is None},
        )
    return {"mensaje": "Contraseña restablecida", "password_temporal": None if datos else clave}
