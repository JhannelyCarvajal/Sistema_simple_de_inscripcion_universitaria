from pathlib import Path

from fastapi import FastAPI
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from psycopg import Error as PsycopgError
from starlette.exceptions import HTTPException as StarletteHTTPException

from . import errores
from .config import settings
from .routers import (
    academico,
    auth,
    calificaciones,
    inscripciones,
    periodos,
    personas,
    reportes,
)
from .seguridad import ErrorApp

app = FastAPI(
    title="Sistema de Inscripción Universitaria",
    version="1.0.0",
    description="API de inscripción universitaria con control por roles",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.add_exception_handler(ErrorApp, errores.manejar_error_app)
app.add_exception_handler(PsycopgError, errores.manejar_error_bd)
app.add_exception_handler(StarletteHTTPException, errores.manejar_http)
app.add_exception_handler(RequestValidationError, errores.manejar_validacion)

app.include_router(auth.router)
app.include_router(academico.router)
app.include_router(periodos.router)
app.include_router(personas.router)
app.include_router(inscripciones.router)
app.include_router(calificaciones.router)
app.include_router(reportes.router)

frontend = Path(__file__).resolve().parent.parent / "frontend"
build = frontend / "dist"
directorio_frontend = build if (build / "index.html").is_file() else frontend
if directorio_frontend.is_dir():
    app.mount("/", StaticFiles(directory=str(directorio_frontend), html=True), name="frontend")
