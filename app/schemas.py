from datetime import date, time
from typing import Optional

from pydantic import BaseModel, ConfigDict, EmailStr, Field, model_validator


class EntradaBase(BaseModel):
    model_config = ConfigDict(extra="forbid")


class LoginIn(EntradaBase):
    email: EmailStr
    password: str


class CambiarPasswordIn(EntradaBase):
    actual: str
    nueva: str = Field(min_length=8)


class ResetPasswordIn(EntradaBase):
    nueva: str = Field(min_length=8)


class FacultadIn(EntradaBase):
    nombre: str = Field(min_length=2)


class CarreraIn(EntradaBase):
    facultad_id: int
    nombre: str = Field(min_length=2)
    duracion_semestres: int = Field(gt=0, le=20)


class MateriaIn(EntradaBase):
    codigo: str = Field(min_length=2)
    nombre: str = Field(min_length=2)
    creditos: int = Field(gt=0, le=30)


class PlanIn(EntradaBase):
    materia_id: int
    semestre: int = Field(ge=1, le=12)


class PrerrequisitoIn(EntradaBase):
    prerrequisito_id: int


class PeriodoIn(EntradaBase):
    nombre: str = Field(min_length=3)
    fecha_inicio: date
    fecha_fin: date
    inscripcion_inicio: date
    inscripcion_fin: date

    @model_validator(mode="after")
    def fechas_coherentes(self):
        if self.fecha_fin <= self.fecha_inicio:
            raise ValueError("La fecha de fin debe ser posterior al inicio")
        if self.inscripcion_fin < self.inscripcion_inicio:
            raise ValueError("La fecha de fin de inscripción no puede ser menor al inicio")
        return self


class AulaIn(EntradaBase):
    nombre: str = Field(min_length=1)
    capacidad: int = Field(gt=0)


class GrupoIn(EntradaBase):
    materia_id: int
    periodo_id: int
    docente_id: Optional[int] = None
    aula_id: Optional[int] = None
    paralelo: str = Field(min_length=1, max_length=5)
    cupo_maximo: int = Field(gt=0)


class HorarioIn(EntradaBase):
    dia_semana: int = Field(ge=1, le=7)
    hora_inicio: time
    hora_fin: time

    @model_validator(mode="after")
    def horas_coherentes(self):
        if self.hora_fin <= self.hora_inicio:
            raise ValueError("La hora de fin debe ser posterior a la de inicio")
        return self


class EstudianteIn(EntradaBase):
    carrera_id: int
    codigo: str = Field(min_length=2)
    cedula: str = Field(min_length=2)
    nombres: str = Field(min_length=2)
    apellidos: str = Field(min_length=2)
    email: EmailStr
    password: Optional[str] = Field(default=None, min_length=8)
    telefono: Optional[str] = None
    fecha_nacimiento: Optional[date] = None


class EstudianteUpdate(EntradaBase):
    carrera_id: Optional[int] = None
    codigo: Optional[str] = None
    cedula: Optional[str] = None
    nombres: Optional[str] = None
    apellidos: Optional[str] = None
    telefono: Optional[str] = None
    fecha_nacimiento: Optional[date] = None


class DocenteIn(EntradaBase):
    cedula: str = Field(min_length=2)
    nombres: str = Field(min_length=2)
    apellidos: str = Field(min_length=2)
    especialidad: Optional[str] = None
    email: EmailStr
    password: Optional[str] = Field(default=None, min_length=8)


class DocenteUpdate(EntradaBase):
    cedula: Optional[str] = None
    nombres: Optional[str] = None
    apellidos: Optional[str] = None
    especialidad: Optional[str] = None


class EstadoIn(EntradaBase):
    estado: str = Field(pattern="^(activo|inactivo|egresado)$")


class InscripcionIn(EntradaBase):
    grupo_id: int


class AdminInscripcionIn(EntradaBase):
    estudiante_id: int
    grupo_id: int


class NotaItem(EntradaBase):
    inscripcion_id: int
    nota_final: float = Field(ge=0, le=100)


class NotasIn(EntradaBase):
    notas: list[NotaItem]
