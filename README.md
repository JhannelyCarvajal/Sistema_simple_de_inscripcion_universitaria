# Sistema de Inscripción Universitaria

API REST + frontend web para gestionar la inscripción de estudiantes a grupos de materias, el registro de notas por docentes y la administración de la estructura académica.

**Stack:** Python 3.12, FastAPI, uvicorn, PostgreSQL 18, psycopg 3, JWT (PyJWT), Argon2, Pydantic v2, **Vue 3 + Vite** en el frontend (TypeScript no, JavaScript). Framework backend: FastAPI. Framework frontend: Vue 3.

---

## 1. Concepto clave

El estudiante **no se inscribe a una materia, sino a un grupo**. Un grupo es una materia en un periodo, con docente, aula, paralelo, horarios y cupo máximo.

La base de datos `SISTEMA_INSCRIPCION_UNIVERSITARIA` contiene las tablas, vistas, llaves foráneas, restricciones CHECK y el trigger `validar_inscripcion()`. Ese trigger valida periodo abierto, cupo, materia repetida y prerrequisitos. El backend traduce esos errores y agrega las validaciones que la BD no cubre: choque de horarios, límite de créditos, pertenencia al plan de estudios, permisos por rol y ciclos de prerrequisitos.

---

## 2. Estructura del repositorio

```
.
├── app/
│   ├── main.py              # aplicación FastAPI, CORS, manejo de errores, routers y frontend
│   ├── config.py            # lectura de .env
│   ├── db.py                # pool de conexiones psycopg 3 y helpers
│   ├── seguridad.py         # hash Argon2, JWT y dependencias de rol
│   ├── errores.py           # traducción de SQLSTATE a respuestas {detail, codigo}
│   ├── schemas.py           # modelos Pydantic de entrada
│   ├── auxiliares.py        # validaciones compartidas de inscripción y horarios
│   └── routers/
│       ├── auth.py          # login, /me, cambiar contraseña
│       ├── academico.py     # facultades, carreras, materias, plan, prerrequisitos
│       ├── periodos.py      # periodos, aulas, grupos, horarios
│       ├── personas.py      # estudiantes, docentes, reset de contraseña
│       ├── inscripciones.py # oferta, inscripción, retiro, historial, inscripción manual
│       ├── calificaciones.py# grupos del docente, inscritos, notas, horario
│       └── reportes.py      # dashboard, ocupación, sin inscripciones, CSV
├── web/                     # frontend Vue 3 + Vite (src/App.vue, src/styles.css)
│   ├── package.json
│   ├── vite.config.js      # compila a ../frontend/dist
│   └── src/
├── frontend/                # dist/ compilado por Vite; se sirve desde FastAPI
├── migrations/              # 001_auditoria.sql (tabla de auditoría)
├── tests/                   # pruebas automatizadas con pytest
├── crear_admin.py           # crea/actualiza el primer administrador con hash real
├── requirements.txt
├── .env.example
└── README.md
```

> El archivo `.env` real **no se sube al repositorio** (está en `.gitignore`). Copia `.env.example` como `.env` y ajusta los valores.

---

## 3. Requisitos previos

- Python 3.12
- PostgreSQL 18 con la base de datos `SISTEMA_INSCRIPCION_UNIVERSITARIA` ya creada y con el esquema/datos de ejemplo cargados.
- Acceso por TCP en `localhost:5432` con el usuario `postgres`.

---

## 4. Instalación y ejecución

```bash
# 1) Crear entorno virtual (recomendado)
python -m venv .venv
.venv\Scripts\activate        # Windows
# source .venv/bin/activate   # Linux/Mac

# 2) Instalar dependencias del backend
pip install -r requirements.txt

# 3) Instalar y compilar el frontend Vue 3 + Vite
cd web && npm install && npm run build && cd ..

# 4) Copiar la configuración de ejemplo y editarla
copy .env.example .env        # Windows
# cp .env.example .env        # Linux/Mac

# 5) Aplicar la migración de auditoría (si la BD ya existía)
psql -U postgres -d SISTEMA_INSCRIPCION_UNIVERSITARIA -f migrations/001_auditoria.sql

# 6) Crear el administrador con contraseña hasheada
python crear_admin.py

# 7) Levantar la API
uvicorn app.main:app --reload

# 8) Ejecutar las pruebas (con la BD levantada)
python -m pytest -q tests
```

- Frontend: <http://127.0.0.1:8000>
- Documentación interactiva: <http://127.0.0.1:8000/docs>
- Esquema OpenAPI: <http://127.0.0.1:8000/openapi.json>

En esta máquina, si `python` apunta a otra instalación, usa `C:\Users\HP\AppData\Local\Programs\Python\Python312\python.exe` o `py -3.12`.

---

## 5. Configuración (`.env`)

| Variable | Valor de ejemplo / actual | Para qué sirve |
|---|---|---|
| `DATABASE_URL` | `postgresql://postgres:1234@localhost:5432/SISTEMA_INSCRIPCION_UNIVERSITARIA` | Cadena de conexión. Cambia usuario/contraseña/host según tu instalación. |
| `SECRET_KEY` | `cambiar-esta-clave-en-produccion-2026-sistema-inscripcion` | Firma de los JWT. **Cámbiala en producción** por una cadena larga y aleatoria. |
| `ALGORITHM` | `HS256` | Algoritmo del JWT. |
| `ACCESS_TOKEN_EXPIRE_HOURS` | `8` | Duración del token. |
| `MAX_CREDITOS` | `24` | Límite de créditos por estudiante y periodo. |
| `NOTA_APROBACION` | `51` | Nota mínima para aprobar. |
| `CORS_ORIGINS` | `*` | Orígenes permitidos. En producción pon, por ejemplo, `https://mi-frontend.com`. |

**Importante:** nunca subas `.env` al repositorio. Para producción usa una clave secreta nueva y contraseñas distintas a las de ejemplo.

---

## 6. Credenciales de la demo

Estas cuentas ya existen en la base de datos de ejemplo y tienen contraseñas hasheadas con Argon2:

| Rol | Correo | Contraseña |
|---|---|---|
| Administrador | `admin@universidad.edu` | `Admin1234!` |
| Docente | `docente1@universidad.edu` | `Docente123!` |
| Estudiante | `estudiante1@universidad.edu` | `Estudiante123!` |

El comando `python crear_admin.py` permite crear/actualizar otra cuenta de administrador:

```bash
python crear_admin.py --email tu@correo.com --password TuClaveSegura123
```

Para cambiar la contraseña de cualquier usuario desde la API (como administrador):

```
POST /api/usuarios/{id}/reset-password
{"nueva": "NuevaClave123"}
```

Cada usuario puede cambiar la suya con `POST /api/auth/cambiar-password`, enviando `actual` y `nueva`.

Datos de ejemplo relevantes: carrera "Ingeniería de Sistemas", materias MAT101, MAT102, INF101 e INF102, periodo `2027-I`, grupos MAT101-A e INF101-A, estudiante Ana Quispe (`EST-0001`).

---

## 7. Roles y permisos

| Rol | Permisos |
|---|---|
| **Administrador** | CRUD completo de estructura académica, periodos, aulas, grupos y horarios; alta de estudiantes y docentes; inscripción/retiro manual; dashboard y reportes. |
| **Docente** | Ver sus grupos, ver inscritos de sus grupos y registrar notas finales. No puede ver grupos de otros docentes (403). |
| **Estudiante** | Ver oferta, inscribirse, retirarse, ver horario, inscripciones e historial. Solo ve sus propios datos. |

El `usuario_id` y el rol siempre salen del JWT; nunca se toman del navegador. Todas las consultas usan parámetros `%s` (sin concatenación SQL).

---

## 8. Autenticación

- `POST /api/auth/login` con `{"email": "...", "password": "..."}` devuelve `access_token`, `token_type`, `rol`, `nombre` y `usuario_id`. Expira en 8 horas.
- Enviar el token como `Authorization: Bearer <token>`.
- `GET /api/auth/me` devuelve usuario, rol y ficha (estudiante o docente).
- Si las credenciales son incorrectas o el usuario está inactivo: **401** con mensaje genérico.
- Sin token: **401**. Rol insuficiente o dato ajeno: **403**. Registro inexistente: **404**.

---

## 9. Endpoints

### Autenticación
| Método | Ruta | Quién |
|---|---|---|
| POST | `/api/auth/login` | Público |
| GET | `/api/auth/me` | Todos |
| POST | `/api/auth/cambiar-password` | Todos |

### Administrador
| Método | Ruta | Descripción |
|---|---|---|
| GET, POST, PUT, DELETE | `/api/facultades`, `/api/carreras`, `/api/materias`, `/api/aulas` | CRUD de estructura académica |
| GET, POST, DELETE | `/api/carreras/{id}/plan` | Plan de estudios agrupado por semestre |
| GET, POST, DELETE | `/api/materias/{id}/prerrequisitos` | Prerrequisitos con prevención de ciclos |
| GET, POST, PUT, DELETE | `/api/periodos` | Periodos académicos |
| POST | `/api/periodos/{id}/activar` | Deja solo un periodo activo (transacción) |
| GET, POST, PUT, DELETE | `/api/grupos` (filtros `periodo_id`, `materia_id`) | Grupos |
| GET, POST, DELETE | `/api/grupos/{id}/horarios` | Bloques horarios |
| GET, POST, PUT, PATCH | `/api/estudiantes`, `/api/docentes` | Personas; `PATCH /{id}/estado` cambia estado |
| POST | `/api/usuarios/{id}/reset-password` | Restablecer contraseña |
| GET | `/api/admin/grupos/{id}/inscritos` | Inscritos de un grupo |
| POST | `/api/admin/inscripciones` | Inscripción manual |
| PATCH | `/api/admin/inscripciones/{id}/retirar` | Retiro manual |
| GET | `/api/admin/dashboard` | Indicadores |
| GET | `/api/admin/reportes/ocupacion` | Ocupación (`?csv_export=true` exporta CSV) |
| GET | `/api/admin/reportes/sin-inscripciones` | Estudiantes sin inscripción en el periodo activo |
| GET | `/api/admin/auditoria` | Historial de cambios (quién, qué y cuándo); acepta `limit`/`offset` |

### Estudiante
| Método | Ruta | Descripción |
|---|---|---|
| GET | `/api/estudiante/resumen` | Periodo activo, estado de inscripciones, créditos y materias |
| GET | `/api/estudiante/oferta` | Grupos del plan de su carrera (`?semestre=&q=`) con banderas |
| POST | `/api/estudiante/inscripciones` | `{"grupo_id": 1}` |
| PATCH | `/api/estudiante/inscripciones/{id}/retirar` | Retiro (nunca DELETE) |
| GET | `/api/estudiante/horario` | Bloques semanales |
| GET | `/api/estudiante/inscripciones` | Inscripciones del periodo actual |
| GET | `/api/estudiante/historial` | Historial, promedio, créditos aprobados y avance |

La oferta devuelve por grupo: materia, créditos, semestre, paralelo, docente, aula, horarios, cupos y las banderas `ya_inscrito`, `ya_aprobada`, `cumple_prerrequisitos` (con `prerrequisitos_faltantes`), `tiene_choque`, `puede_inscribirse` y `razones`.

### Docente
| Método | Ruta | Descripción |
|---|---|---|
| GET | `/api/docente/grupos` | Sus grupos con inscritos y horarios |
| GET | `/api/docente/grupos/{id}/inscritos` | Solo sus grupos (403 si es ajeno); acepta `limit`/`offset` |
| PUT | `/api/docente/grupos/{id}/notas` | `{"notas":[{"inscripcion_id":1,"nota_final":70}]}` |
| GET | `/api/docente/horario` | Horario semanal del docente |

Las listas largas aceptan `limit` y `offset`.

---

## 10. Reglas de negocio

| Regla | Dónde se valida |
|---|---|
| Periodo de inscripciones abierto | Trigger BD (`P0001`) + estado mostrado en pantalla |
| Cupo disponible | Trigger BD con bloqueo de fila (`P0002`) |
| No repetir materia en el periodo | Trigger BD (`P0003`) |
| Prerrequisitos aprobados | Trigger BD (`P0004`) + lista de faltantes en la oferta |
| No inscribirse dos veces al mismo grupo | UNIQUE + reinscripción con `UPDATE` |
| Cédula, email y códigos únicos | UNIQUE + mensaje claro |
| Horas, fechas y notas 0-100 | CHECK en BD + Pydantic |
| Choque de horarios del estudiante | Código |
| Límite de créditos por periodo | Código (`MAX_CREDITOS`) |
| Solo materias del plan de su carrera | Código |
| Permisos por rol y por dueño de los datos | Código |
| Ciclos de prerrequisitos | Código (recorrido recursivo antes de insertar) |
| Choque de aula/docente en horarios | Código (mismo día y periodo) |

### Inscripción (orden del backend)
1. `estudiante_id` del token y estado activo.
2. Grupo existente y materia en el plan de su carrera.
3. Materia no aprobada previamente.
4. Sin choque de horario con inscripciones activas del periodo.
5. Créditos actuales + créditos de la materia ≤ `MAX_CREDITOS`.
6. `INSERT` en `inscripciones`; el trigger valida periodo, cupo, materia repetida y prerrequisitos.
7. Si el `INSERT` falla por el UNIQUE `(estudiante_id, grupo_id)` y el estado anterior es `retirado`, se hace `UPDATE ... SET estado='inscrito', fecha_inscripcion=now()` (reinscripción sin duplicar filas).

### Retiro
Solo si la inscripción es del estudiante, está `inscrito`, no tiene nota y el periodo no ha terminado. Se hace `UPDATE estado='retirado'`; el cupo se libera porque los conteos ignoran los retirados.

### Notas
Nota entre 0 y 100, inscripciones del grupo en estado `inscrito`/`aprobado`/`reprobado`, periodo ya iniciado y todo en una sola transacción. Estado final: `aprobado` si nota ≥ `NOTA_APROBACION`, si no `reprobado`.

---

## 11. Manejo de errores

Respuesta con `detail` (mensaje para el usuario) y `codigo` (texto fijo para el frontend):

```json
{"detail": "No hay cupos disponibles en este grupo", "codigo": "CUPO_LLENO"}
```

| SQLSTATE | HTTP | Código | Mensaje sugerido |
|---|---|---|---|
| `P0001` | 409 | `PERIODO_CERRADO` | Las inscripciones de este periodo no están abiertas |
| `P0002` | 409 | `CUPO_LLENO` | No hay cupos disponibles en este grupo |
| `P0003` | 409 | `MATERIA_REPETIDA` | Ya estás inscrito en esta materia en este periodo |
| `P0004` | 422 | `PRERREQUISITOS_PENDIENTES` | No cumples los prerrequisitos de esta materia |
| `23505` | 409 | `DUPLICADO` | Ya existe un registro con esos datos |
| `23503` | 409 | `REFERENCIA_INVALIDA` | El registro está relacionado con otros o la referencia no existe |
| `23514` | 422 | `DATO_INVALIDO` | Algún dato no cumple las reglas |

Además: 401 sin token o inválido, 403 por rol o dato ajeno, 404 si no existe, 422 si Pydantic rechaza el cuerpo.

---

## 12. Frontend (Vue 3 + Vite)

El frontend está hecho con **Vue 3** (Composition API) y **Vite**. El código fuente está en `web/src/App.vue`; `npm run build` genera `frontend/dist/`, que es lo que FastAPI sirve en `/`. Si no existe el build, se sirve el `frontend/` anterior como respaldo. Para desarrollar con recarga automática: `cd web && npm run dev` (Vite proxyea `/api` al puerto 8000).

Incluye login, menú por rol y cambio de contraseña. La búsqueda es **server-side y con debounce de 300 ms**: el cuadro de cada lista envía `?q=` a la API y el backend filtra con `ILIKE` usando parámetros (sin concatenación SQL). Antes el cuadro aparecía en pantallas donde el servidor no filtraba; ahora funciona en facultades, carreras, materias, aulas, periodos, grupos, estudiantes, docentes y oferta.

- **Administrador:** dashboard, facultades, carreras, materias con prerrequisitos, plan de estudios, periodos con botón Activar, aulas, grupos con horarios e inscritos, estudiantes, docentes, reportes y exportación CSV.
- **Estudiante:** resumen, oferta con filtros y botón Inscribirme (deshabilitado con razones), grilla semanal de horario, inscripciones con botón Retirarme e historial con promedio y avance.
- **Docente:** mis grupos, lista de inscritos con formulario de notas y mi horario.

### Mejoras implementadas

- **Concurrencia:** al inscribir se bloquea la fila del estudiante (`SELECT ... FOR UPDATE`), por lo que dos solicitudes simultáneas no pueden superar el límite de créditos ni crear un choque de horario. El trigger sigue bloqueando el grupo para el cupo.
- **Errores en vivo:** el frontend muestra un banner con el error devuelto por la API y valida los formularios mientras se escribe (correo, rangos numéricos, fechas, horas, contraseñas, cupo vs. capacidad del aula, notas 0-100). El botón Guardar se deshabilita hasta que el formulario es válido.
- **Restricciones de formato:** nombres, apellidos, facultades, carreras, materias y especialidades solo aceptan letras (con acentos, espacios, guión y apóstrofo); códigos, parámetros y nombres de aula solo letras/números/guiones; cédulas y teléfonos solo números. Los caracteres no permitidos se descartan al escribir y los modelos Pydantic vuelven a validar en el servidor. Las contraseñas sí permiten símbolos, porque forman parte de su seguridad.
- **Restricciones de usuario:** el retiro manual del administrador usa las mismas reglas que el del estudiante (no retira inscripciones calificadas ni de un periodo terminado); las notas solo se pueden registrar entre `fecha_inicio` y `fecha_fin`; no se puede reducir la capacidad de un aula por debajo del cupo de sus grupos.
- **Auditoría:** tabla `auditoria` y endpoint `/api/admin/auditoria`. Registra inscripciones, reinscripciones, retiros, notas (con nota/estado anterior y nuevo), reset de contraseñas, cambio de estado y activación de periodos, con usuario y fecha.
- **Rendimiento:** la oferta calcula los choques de todos los grupos con una sola consulta en lugar de una por grupo; la búsqueda usa `ILIKE` parametrizado y debounce en el cliente.
- **Pruebas:** `tests/test_api.py` cubre roles, duplicados, reinscripción, choques, créditos, retiros, notas, capacidad de aula, ciclos, auditoría y CSV.

---

## 13. Verificación / casos de prueba

Ejecuta la suite automatizada con la base de datos levantada:

```bash
python -m pytest -q tests
# 9 passed

# Pruebas de botones del frontend (requiere npm install en web/)
cd web
node smoke_buttons.mjs admin
node smoke_buttons.mjs estudiante
node smoke_buttons.mjs docente
```

Además, con los datos de ejemplo se validaron estos casos:

| Caso | Resultado |
|---|---|
| Inscripción normal de Ana en MAT101-A | 201, estado `inscrito` |
| Repetir el mismo grupo | 409 `DUPLICADO`, el cupo no cambia |
| Tercer estudiante en INF101-A (cupo 2) | 409 `CUPO_LLENO` |
| INF102 sin INF101 aprobado | 422 `PRERREQUISITOS_PENDIENTES` |
| Retiro y reinscripción | estado vuelve a `inscrito`, sin filas duplicadas |
| Dos grupos con horario solapado | choque rechazado por el código |
| Superar `MAX_CREDITOS` | 409 `LIMITE_CREDITOS` |
| Nota 70 | estado `aprobado` y habilita INF102 |
| Docente consultando grupo ajeno | 403 `PROHIBIDO` |
| Eliminar facultad con carreras | 409 `REFERENCIA_INVALIDA` |
| Ciclo de prerrequisitos | 409 `CICLO_PRERREQUISITOS` |
| Retiro de inscripción con nota (estudiante o admin) | 409 `YA_CALIFICADA` |
| Notas fuera de la ventana del periodo | 409 `PERIODO_NO_INICIADO` / `PERIODO_FINALIZADO` |
| Bajar la capacidad de un aula con grupos asignados | 409 `CAPACIDAD_INSUFICIENTE` |
| Consultar auditoría | lista con usuario, acción, tabla, registro y fecha |

**Nota de fechas:** el periodo `2027-I` permite inscripciones hasta `2027-02-28` (hoy dentro de la ventana) pero comienza académicamente el `2027-03-01`. Por eso registrar notas antes de esa fecha responde `PERIODO_NO_INICIADO`, tal como indica la regla. Para probar notas antes, cambia temporalmente `fecha_inicio` del periodo en la BD.

---

## 14. Mejoras opcionales

Lista de espera, comprobante PDF, notificaciones por correo, pagos/matrícula y notas por parcial. La auditoría de cambios ya está implementada (sección 12).
