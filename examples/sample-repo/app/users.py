"""User lookup and creation, built on the safe ``db.run_query`` helper."""

from __future__ import annotations

import sqlite3

from app.db import run_query, run_write


def get_user_by_id(connection: sqlite3.Connection, user_id: int) -> sqlite3.Row | None:
    rows = run_query(connection, "SELECT * FROM users WHERE id = ?", (user_id,))
    return rows[0] if rows else None


def find_users_by_name(connection: sqlite3.Connection, name: str) -> list[sqlite3.Row]:
    # Parameterized — values never interpolated into the SQL string.
    return run_query(connection, "SELECT * FROM users WHERE name = ?", (name,))


def create_user(connection: sqlite3.Connection, name: str, email: str) -> int:
    return run_write(
        connection,
        "INSERT INTO users (name, email) VALUES (?, ?)",
        (name, email),
    )


