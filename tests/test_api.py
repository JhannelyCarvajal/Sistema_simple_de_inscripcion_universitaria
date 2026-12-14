import pytest
from fastapi.testclient import TestClient

from app.config import settings
from app.db import connection, cursor
from app.main import app

client = TestClient(app)


def sql(consulta, parametros=None):
    with connection() as conn, cursor(conn) as cur:
        cur.execute(consulta, parametros)


def uno(consulta, parametros=None):
    with connection() as conn, cursor(conn) as cur:
        return cur.execute(consulta, parametros).fetchone()


def login(email, password):
    return client.post("/api/auth/login", json={"email": email, "password": password})


def headers(rol):
    cuentas = {
        "admin": ("admin@universidad.edu", "Admin1234!"),
        "estudiante": ("estudiante1@universidad.edu", "Estudiante123!"),
        "docente": ("docente1@universidad.edu", "Docente123!"),
    }
    return {"Authorization": "Bearer " + login(*cuentas[rol]).json()["access_token"]}


@pytest.fixture(autouse=True)
def preservar_datos():
    with connection() as conn, cursor(conn) as cur:
        inscripciones = [f["id"] for f in cur.execute("SELECT id FROM inscripciones").fetchall()]
        max_aud = cur.execute("SELECT COALESCE(MAX(id), 0) AS n FROM auditoria").fetchone()["n"]
        periodo = cur.execute("SELECT fecha_inicio, fecha_fin FROM periodos_academicos WHERE id=1").fetchone()
        aula = cur.execute("SELECT capacidad FROM aulas WHERE id=2").fetchone()
    yield
    with connection() as conn, cursor(conn) as cur:
        if inscripciones:
            cur.execute("DELETE FROM inscripciones WHERE id <> ALL(%s)", (inscripciones,))
        else:
            cur.execute("DELETE FROM inscripciones")
        cur.execute("DELETE FROM auditoria WHERE id > %s", (max_aud,))
        cur.execute("DELETE FROM estudiantes WHERE codigo LIKE 'TEST-%'")
        cur.execute("DELETE FROM usuarios WHERE email LIKE 'test%@universidad.edu'")
        cur.execute("DELETE FROM horarios WHERE grupo_id > 2")
        cur.execute("DELETE FROM grupos WHERE id > 2")
        cur.execute("DELETE FROM prerrequisitos WHERE materia_id=3 AND prerrequisito_id=4")
        cur.execute("UPDATE aulas SET capacidad=%s WHERE id=2", (aula["capacidad"],))
        cur.execute(
            "UPDATE periodos_academicos SET fecha_inicio=%s, fecha_fin=%s WHERE id=1",
            (periodo["fecha_inicio"], periodo["fecha_fin"]),
        )


def test_login_y_roles():
    assert login("admin@universidad.edu", "clave-mala").status_code == 401
    assert login("admin@universidad.edu", "Admin1234!").status_code == 200
    assert client.get("/api/auth/me").status_code == 401
    assert client.get("/api/admin/dashboard", headers=headers("docente")).status_code == 403
    assert client.get("/api/admin/dashboard", headers=headers("admin")).status_code == 200


def test_duplicado_retiro_y_reinscripcion():
    h = headers("estudiante")
    assert client.post("/api/estudiante/inscripciones", headers=h, json={"grupo_id": 1}).status_code == 201
    repetir = client.post("/api/estudiante/inscripciones", headers=h, json={"grupo_id": 1})
    assert repetir.status_code == 409 and repetir.json()["codigo"] == "DUPLICADO"
    fila = uno("SELECT id FROM inscripciones WHERE grupo_id=1 ORDER BY id DESC LIMIT 1")
    assert client.patch(f"/api/estudiante/inscripciones/{fila['id']}/retirar", headers=h).status_code == 200
    reins = client.post("/api/estudiante/inscripciones", headers=h, json={"grupo_id": 1})
    assert reins.status_code == 201 and reins.json()["accion"] == "reinscrita"
    assert uno("SELECT COUNT(*) AS n FROM inscripciones WHERE grupo_id=1")["n"] == 1


def test_retiro_rechaza_inscripcion_calificada():
    h = headers("estudiante")
    client.post("/api/estudiante/inscripciones", headers=h, json={"grupo_id": 1})
    id_ins = uno("SELECT id FROM inscripciones WHERE grupo_id=1 LIMIT 1")["id"]
    sql("UPDATE inscripciones SET nota_final=70 WHERE id=%s", (id_ins,))
    r = client.patch(f"/api/estudiante/inscripciones/{id_ins}/retirar", headers=h)
    assert r.status_code == 409 and r.json()["codigo"] == "YA_CALIFICADA"
    r = client.patch(f"/api/admin/inscripciones/{id_ins}/retirar", headers=headers("admin"))
    assert r.status_code == 409 and r.json()["codigo"] == "YA_CALIFICADA"


def test_choque_de_horario_y_limite_de_creditos(monkeypatch):
    h = headers("estudiante")
    admin = headers("admin")
    client.post("/api/estudiante/inscripciones", headers=h, json={"grupo_id": 1})
    grupo = client.post("/api/grupos", headers=admin, json={
        "materia_id": 2, "periodo_id": 1, "paralelo": "Z", "cupo_maximo": 5,
    }).json()
    client.post(f"/api/grupos/{grupo['id']}/horarios", headers=admin, json={
        "dia_semana": 1, "hora_inicio": "08:30", "hora_fin": "09:30",
    })
    r = client.post("/api/estudiante/inscripciones", headers=h, json={"grupo_id": grupo["id"]})
    assert r.status_code == 409 and r.json()["codigo"] == "CHOQUE_DE_HORARIO"

    monkeypatch.setattr(settings, "max_creditos", 1)
    r = client.post("/api/estudiante/inscripciones", headers=h, json={"grupo_id": 2})
    assert r.status_code == 409 and r.json()["codigo"] == "LIMITE_CREDITOS"


def test_capacidad_de_aula_y_ciclo_de_prerrequisitos():
    admin = headers("admin")
    r = client.put("/api/aulas/2", headers=admin, json={"nombre": "Lab-1", "capacidad": 1})
    assert r.status_code == 409 and r.json()["codigo"] == "CAPACIDAD_INSUFICIENTE"
    r = client.post("/api/materias/3/prerrequisitos", headers=admin, json={"prerrequisito_id": 4})
    assert r.status_code == 409 and r.json()["codigo"] == "CICLO_PRERREQUISITOS"


def test_notas_fuera_de_ventana_y_auditoria():
    h = headers("estudiante")
    admin = headers("admin")
    doc = headers("docente")
    client.post("/api/estudiante/inscripciones", headers=h, json={"grupo_id": 1})
    id_ins = uno("SELECT id FROM inscripciones WHERE grupo_id=1 LIMIT 1")["id"]

    sql("UPDATE periodos_academicos SET fecha_inicio=DATE '2026-01-01', fecha_fin=DATE '2026-06-01' WHERE id=1")
    r = client.put("/api/docente/grupos/1/notas", headers=doc, json={
        "notas": [{"inscripcion_id": id_ins, "nota_final": 70}],
    })
    assert r.status_code == 409 and r.json()["codigo"] == "PERIODO_FINALIZADO"
    sql("UPDATE periodos_academicos SET fecha_inicio=DATE '2026-01-01', fecha_fin=DATE '2027-12-31' WHERE id=1")

    r = client.put("/api/docente/grupos/1/notas", headers=doc, json={
        "notas": [{"inscripcion_id": id_ins, "nota_final": 70}],
    })
    assert r.status_code == 200
    assert uno("SELECT estado FROM inscripciones WHERE id=%s", (id_ins,))["estado"] == "aprobado"
    auditoria = client.get("/api/admin/auditoria", headers=admin).json()
    assert any(x["accion"] == "NOTA" for x in auditoria)


def test_restricciones_de_formato():
    admin = headers("admin")
    r = client.post("/api/materias", headers=admin, json={
        "codigo": "MAT@101", "nombre": "Cálculo III", "creditos": 4,
    })
    assert r.status_code == 422 and r.json()["codigo"] == "DATO_INVALIDO"

    r = client.post("/api/estudiantes", headers=admin, json={
        "carrera_id": 1, "codigo": "TEST-1", "cedula": "abc123",
        "nombres": "Ana", "apellidos": "Pérez", "email": "test1@universidad.edu",
        "password": "Clave1234!",
    })
    assert r.status_code == 422 and r.json()["codigo"] == "DATO_INVALIDO"

    r = client.post("/api/estudiantes", headers=admin, json={
        "carrera_id": 1, "codigo": "TEST-1", "cedula": "9000011",
        "nombres": "Ana María", "apellidos": "Pérez", "email": "test1@universidad.edu",
        "password": "Clave1234!",
    })
    assert r.status_code == 201
    assert login("test1@universidad.edu", "Clave1234!").status_code == 200


def test_busqueda_en_todas_las_listas():
    admin = headers("admin")
    casos = {
        "/api/facultades?q=ciencias": 1,
        "/api/carreras?q=sistemas": 1,
        "/api/materias?q=INF101": 1,
        "/api/aulas?q=lab": 1,
        "/api/periodos?q=2027": 1,
        "/api/grupos?q=INF101": 1,
        "/api/estudiantes?q=Ana": 1,
    }
    for ruta, esperado in casos.items():
        respuesta = client.get(ruta, headers=admin)
        assert respuesta.status_code == 200, ruta
        assert len(respuesta.json()) == esperado, ruta

    assert client.get("/api/materias?q=noexiste", headers=admin).json() == []


def test_reportes_y_exportacion_csv():
    admin = headers("admin")
    assert client.get("/api/admin/dashboard", headers=admin).status_code == 200
    r = client.get("/api/admin/reportes/ocupacion?csv_export=true", headers=admin)
    assert r.status_code == 200 and r.headers["content-type"].startswith("text/csv")
