"""Acceso a PostgreSQL con un pool de conexiones."""
import json

from psycopg.rows import dict_row
from psycopg.types.json import Jsonb
from psycopg_pool import ConnectionPool

from .config import CONFIG

pool = ConnectionPool(
    CONFIG.database_url,
    min_size=1,
    max_size=5,
    open=False,
    kwargs={"row_factory": dict_row, "autocommit": True},
)


def a_json(valor) -> str:
    return json.dumps(valor, ensure_ascii=False, default=str)


def jsonb(valor):
    return None if valor is None else Jsonb(valor, dumps=a_json)


def consultar(sql: str, params: tuple = (), uno: bool = False):
    with pool.connection() as conn:
        cursor = conn.execute(sql, params)
        if cursor.description is None:
            return None
        return cursor.fetchone() if uno else cursor.fetchall()
