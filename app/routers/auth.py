from fastapi import APIRouter, Depends, HTTPException

from ..db import connection, cursor
from ..schemas import CambiarPasswordIn, LoginIn
from ..seguridad import (
    crear_token,
    hash_password,
    usuario_actual,
    verificar_password,
)

router = APIRouter(prefix="/api/auth", tags=["autenticación"])


@router.post("/login")
def login(datos: LoginIn):
    with connection() as conn, cursor(conn) as cur:
        usuario = cur.execute(
            """SELECT u.id, u.email, u.password_hash, u.activo, r.nombre AS rol,
                      COALESCE(e.nombres || ' ' || e.apellidos,
                               d.nombres || ' ' || d.apellidos, u.email) AS nombre
                 FROM usuarios u
                 JOIN roles r ON r.id = u.rol_id
                 LEFT JOIN estudiantes e ON e.usuario_id = u.id
                 LEFT JOIN docentes d ON d.usuario_id = u.id
                WHERE lower(u.email) = lower(%s)""",
            (datos.email,),
        ).fetchone()
        if (
            usuario is None
            or not verificar_password(usuario["password_hash"], datos.password)
            or not usuario["activo"]
        ):
            raise HTTPException(status_code=401, detail="Credenciales incorrectas")

        token = crear_token(usuario["id"], usuario["rol"], usuario["nombre"])
        return {
            "access_token": token,
            "token_type": "bearer",
            "rol": usuario["rol"],
            "nombre": usuario["nombre"],
            "usuario_id": usuario["id"],
        }


@router.get("/me")
def me(usuario: dict = Depends(usuario_actual)):
    with connection() as conn, cursor(conn) as cur:
        estudiante = cur.execute(
            "SELECT * FROM estudiantes WHERE usuario_id = %s", (usuario["id"],)
        ).fetchone()
        docente = cur.execute(
            "SELECT * FROM docentes WHERE usuario_id = %s", (usuario["id"],)
        ).fetchone()
    return {
        "usuario_id": usuario["id"],
        "email": usuario["email"],
        "rol": usuario["rol"],
        "nombre": usuario["nombre"],
        "activo": usuario["activo"],
        "ficha": dict(estudiante) if estudiante else (dict(docente) if docente else None),
    }


@router.post("/cambiar-password")
def cambiar_password(datos: CambiarPasswordIn, usuario: dict = Depends(usuario_actual)):
    with connection() as conn, cursor(conn) as cur:
        actual = cur.execute(
            "SELECT password_hash FROM usuarios WHERE id = %s", (usuario["id"],)
        ).fetchone()
        if not verificar_password(actual["password_hash"], datos.actual):
            raise HTTPException(status_code=401, detail="La contraseña actual es incorrecta")
        cur.execute(
            "UPDATE usuarios SET password_hash = %s WHERE id = %s",
            (hash_password(datos.nueva), usuario["id"]),
        )
    return {"mensaje": "Contraseña actualizada"}
