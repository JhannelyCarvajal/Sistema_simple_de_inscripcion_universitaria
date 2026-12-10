from contextlib import contextmanager

from psycopg import sql
from psycopg_pool import ConnectionPool
from psycopg.rows import dict_row

from .config import settings

pool = ConnectionPool(conninfo=settings.database_url, min_size=1, max_size=10, open=True)


@contextmanager
def connection():
    with pool.connection() as conn:
        yield conn


@contextmanager
def cursor(conn, row_factory=dict_row):
    with conn.cursor(row_factory=row_factory) as cur:
        yield cur


def uno(query: str, params=None):
    with connection() as conn, cursor(conn) as cur:
        cur.execute(query, params)
        return cur.fetchone()


def todos(query: str, params=None):
    with connection() as conn, cursor(conn) as cur:
        cur.execute(query, params)
        return cur.fetchall()


def ejecutar(query: str, params=None):
    with connection() as conn, cursor(conn) as cur:
        cur.execute(query, params)
        return cur.rowcount


def existe(tabla: str, registro_id: int) -> bool:
    return uno(
        sql.SQL("SELECT 1 FROM {} WHERE id = %s").format(sql.Identifier(tabla)),
        (registro_id,),
    ) is not None
