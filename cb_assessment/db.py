from __future__ import annotations

from collections.abc import Iterable
from pathlib import Path
from typing import Any

import psycopg
from psycopg.rows import dict_row

from cb_assessment.config import load_settings

ROOT = Path(__file__).resolve().parent.parent


def connect() -> psycopg.Connection:
    settings = load_settings()
    return psycopg.connect(settings.database_url, row_factory=dict_row)


def run_sql_file(path: Path) -> None:
    sql = path.read_text()
    with connect() as conn:
        with conn.cursor() as cur:
            cur.execute(sql)


def setup_database() -> None:
    run_sql_file(ROOT / "db" / "schema.sql")
    run_sql_file(ROOT / "db" / "seed.sql")


def fetch_all(query: str, params: dict[str, Any]) -> list[dict[str, Any]]:
    with connect() as conn:
        with conn.cursor() as cur:
            cur.execute(query, params)
            return list(cur.fetchall())


def execute(query: str, params: dict[str, Any]) -> None:
    with connect() as conn:
        with conn.cursor() as cur:
            cur.execute(query, params)


def first(rows: Iterable[dict[str, Any]]) -> dict[str, Any] | None:
    for row in rows:
        return row
    return None
