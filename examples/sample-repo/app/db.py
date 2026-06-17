"""A thin database helper.

The reviewer uses this file as context when a diff imports ``run_query`` — it
demonstrates the safe, parameterized query style that new code should match.
"""

from __future__ import annotations

import sqlite3
from collections.abc import Sequence
from typing import Any


def get_connection(database_url: str) -> sqlite3.Connection:
    # The sample uses sqlite for simplicity; a real service would dispatch on scheme.
    path = database_url.replace("sqlite:///", "") or ":memory:"
    connection = sqlite3.connect(path)
    connection.row_factory = sqlite3.Row
    return connection


def run_query(
    connection: sqlite3.Connection, sql: str, params: Sequence[Any] = ()
) -> list[sqlite3.Row]:
    """Execute a parameterized query. Callers must pass values via ``params``."""
    cursor = connection.execute(sql, params)
    return cursor.fetchall()


def run_write(connection: sqlite3.Connection, sql: str, params: Sequence[Any] = ()) -> int:
    cursor = connection.execute(sql, params)
    connection.commit()
    return cursor.rowcount


