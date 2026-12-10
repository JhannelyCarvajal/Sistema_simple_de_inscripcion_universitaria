import argparse

from app.config import settings
from app.db import connection, cursor
from app.seguridad import hash_password


def main():
    parser = argparse.ArgumentParser(description="Crear o actualizar el primer administrador")
    parser.add_argument("--email", default="admin@universidad.edu")
    parser.add_argument("--password", default="Admin1234!")
    args = parser.parse_args()

    with connection() as conn, cursor(conn) as cur:
        with conn.transaction():
            rol = cur.execute(
                "SELECT id FROM roles WHERE nombre = 'administrador'"
            ).fetchone()
            if rol is None:
                rol = cur.execute(
                    "INSERT INTO roles (nombre) VALUES ('administrador') RETURNING id"
                ).fetchone()
            exists = cur.execute(
                "SELECT id FROM usuarios WHERE lower(email) = lower(%s)", (args.email,)
            ).fetchone()
            hash_real = hash_password(args.password)
            if exists:
                cur.execute(
                    "UPDATE usuarios SET rol_id = %s, password_hash = %s, activo = true WHERE id = %s",
                    (rol["id"], hash_real, exists["id"]),
                )
                mensaje = "Administrador actualizado"
            else:
                cur.execute(
                    """INSERT INTO usuarios (rol_id, email, password_hash, activo)
                       VALUES (%s, %s, %s, true)""",
                    (rol["id"], args.email, hash_real),
                )
                mensaje = "Administrador creado"
    print(f"{mensaje}: {args.email}")


if __name__ == "__main__":
    main()
