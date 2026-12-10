from datetime import datetime, timedelta, timezone

import jwt
from argon2 import PasswordHasher
from argon2.exceptions import VerifyMismatchError, VerificationError
from fastapi import Depends, Header, HTTPException

from .config import settings
from .db import uno

_ph = PasswordHasher()


class ErrorApp(Exception):
    def __init__(self, status: int, codigo: str, detail: str):
        self.status = status
        self.codigo = codigo
        self.detail = detail
        super().__init__(detail)


def hash_password(clave: str) -> str:
    return _ph.hash(clave)


def verificar_password(hash_guardado: str, clave: str) -> bool:
    if not hash_guardado or hash_guardado == "CAMBIAR_POR_HASH":
        return False
    try:
        return _ph.verify(hash_guardado, clave)
    except (VerifyMismatchError, VerificationError):
        return False


def crear_token(usuario_id: int, rol: str, nombre: str) -> str:
    exp = datetime.now(timezone.utc) + timedelta(hours=settings.access_token_expire_hours)
    payload = {"usuario_id": usuario_id, "rol": rol, "nombre": nombre, "exp": exp}
    return jwt.encode(payload, settings.secret_key, algorithm=settings.algorithm)


def decodificar_token(token: str) -> dict:
    try:
        return jwt.decode(token, settings.secret_key, algorithms=[settings.algorithm])
    except jwt.ExpiredSignatureError:
        raise HTTPException(status_code=401, detail="La sesión ha expirado")
    except jwt.InvalidTokenError:
        raise HTTPException(status_code=401, detail="Token inválido")


def _extraer_token(authorization: str | None = None) -> str:
    if not authorization:
        raise HTTPException(status_code=401, detail="Falta el token de acceso")
    partes = authorization.split()
    if len(partes) != 2 or partes[0].lower() != "bearer":
        raise HTTPException(status_code=401, detail="Formato de token inválido")
    return partes[1]


def usuario_actual(authorization: str | None = Header(default=None)) -> dict:
    payload = decodificar_token(_extraer_token(authorization))
    usuario = uno(
        """SELECT u.id, u.email, u.activo, r.nombre AS rol,
                  COALESCE(e.nombres || ' ' || e.apellidos,
                           d.nombres || ' ' || d.apellidos, u.email) AS nombre
             FROM usuarios u
             JOIN roles r ON r.id = u.rol_id
             LEFT JOIN estudiantes e ON e.usuario_id = u.id
             LEFT JOIN docentes d ON d.usuario_id = u.id
            WHERE u.id = %s""",
        (payload.get("usuario_id"),),
    )
    if usuario is None:
        raise HTTPException(status_code=401, detail="Usuario no encontrado")
    if not usuario["activo"]:
        raise HTTPException(status_code=401, detail="Usuario inactivo")
    return usuario


def requerir_rol(*roles: str):
    def dependencia(usuario: dict = Depends(usuario_actual)) -> dict:
        if usuario["rol"] not in roles:
            raise HTTPException(status_code=403, detail="No tienes permiso para esta acción")
        return usuario

    return dependencia


def estudiante_actual(usuario: dict = Depends(requerir_rol("estudiante"))) -> dict:
    ficha = uno("SELECT * FROM estudiantes WHERE usuario_id = %s", (usuario["id"],))
    if ficha is None:
        raise HTTPException(status_code=404, detail="Ficha de estudiante no encontrada")
    return ficha


def docente_actual(usuario: dict = Depends(requerir_rol("docente"))) -> dict:
    ficha = uno("SELECT * FROM docentes WHERE usuario_id = %s", (usuario["id"],))
    if ficha is None:
        raise HTTPException(status_code=404, detail="Ficha de docente no encontrada")
    return ficha
