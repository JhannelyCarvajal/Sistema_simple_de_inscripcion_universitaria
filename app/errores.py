from fastapi import Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from psycopg import Error as PsycopgError
from starlette.exceptions import HTTPException as StarletteHTTPException

from .seguridad import ErrorApp

SQLSTATE_MAP = {
    "P0001": (409, "PERIODO_CERRADO", "Las inscripciones de este periodo no están abiertas"),
    "P0002": (409, "CUPO_LLENO", "No hay cupos disponibles en este grupo"),
    "P0003": (409, "MATERIA_REPETIDA", "Ya estás inscrito en esta materia en este periodo"),
    "P0004": (422, "PRERREQUISITOS_PENDIENTES", "No cumples los prerrequisitos de esta materia"),
    "23505": (409, "DUPLICADO", "Ya existe un registro con esos datos"),
    "23503": (409, "REFERENCIA_INVALIDA", "El registro está relacionado con otros o la referencia no existe"),
    "23514": (422, "DATO_INVALIDO", "Algún dato no cumple las reglas"),
    "23502": (422, "DATO_INVALIDO", "Faltan datos obligatorios"),
    "22007": (422, "DATO_INVALIDO", "Formato de fecha u hora inválido"),
}

UNIQUE_MESSAGES = {
    "usuarios_email_key": "Ya existe un usuario con ese email",
    "estudiantes_cedula_key": "Ya existe un estudiante con esa cédula",
    "estudiantes_codigo_key": "Ya existe un estudiante con ese código",
    "docentes_cedula_key": "Ya existe un docente con esa cédula",
    "aulas_nombre_key": "Ya existe un aula con ese nombre",
    "facultades_nombre_key": "Ya existe una facultad con ese nombre",
    "carreras_nombre_key": "Ya existe una carrera con ese nombre",
    "materias_codigo_key": "Ya existe una materia con ese código",
    "periodos_academicos_nombre_key": "Ya existe un periodo con ese nombre",
    "grupos_materia_id_periodo_id_paralelo_key": "Ya existe ese paralelo para la materia y el periodo",
    "inscripciones_estudiante_id_grupo_id_key": "El estudiante ya está inscrito en este grupo",
    "plan_estudios_pkey": "La materia ya está en el plan de estudios de esta carrera",
    "prerrequisitos_pkey": "Ese prerrequisito ya está registrado",
}

HTTP_CODES = {
    400: "DATO_INVALIDO",
    401: "NO_AUTORIZADO",
    403: "PROHIBIDO",
    404: "NO_ENCONTRADO",
    405: "METODO_NO_PERMITIDO",
    409: "CONFLICTO",
    422: "DATO_INVALIDO",
}


def traducir_error(error: PsycopgError):
    codigo_sql = getattr(error, "sqlstate", None)
    status, codigo, mensaje = SQLSTATE_MAP.get(
        codigo_sql, (500, "ERROR_INTERNO", "Ocurrió un error inesperado en el servidor")
    )
    if codigo_sql == "23505":
        nombre = getattr(getattr(error, "diag", None), "constraint_name", None)
        mensaje = UNIQUE_MESSAGES.get(nombre, mensaje)
    elif codigo_sql == "23503":
        nombre = getattr(getattr(error, "diag", None), "constraint_name", None)
        if nombre and "fkey" in nombre:
            mensaje = "La referencia indicada no existe o el registro tiene datos dependientes"
    return status, codigo, mensaje


def respuesta_json(status: int, codigo: str, detail: str) -> JSONResponse:
    return JSONResponse(status_code=status, content={"detail": detail, "codigo": codigo})


async def manejar_error_app(request: Request, exc: ErrorApp):
    return respuesta_json(exc.status, exc.codigo, exc.detail)


async def manejar_error_bd(request: Request, exc: PsycopgError):
    status, codigo, mensaje = traducir_error(exc)
    if status >= 500:
        print(f"Error de base de datos: {exc}")
    return respuesta_json(status, codigo, mensaje)


async def manejar_http(request: Request, exc: StarletteHTTPException):
    return respuesta_json(exc.status_code, HTTP_CODES.get(exc.status_code, "ERROR"), str(exc.detail))


async def manejar_validacion(request: Request, exc: RequestValidationError):
    errores = exc.errors()
    primero = errores[0] if errores else {}
    campo = ".".join(str(p) for p in primero.get("loc", []) if p != "body") or "datos"
    mensaje = f"Dato inválido en {campo}: {primero.get('msg', 'revisa el valor enviado')}"
    limpios = [
        {"campo": ".".join(str(p) for p in e.get("loc", []) if p != "body"),
         "mensaje": e.get("msg", "")}
        for e in errores
    ]
    return JSONResponse(
        status_code=422,
        content={"detail": mensaje, "codigo": "DATO_INVALIDO", "errores": limpios},
    )
