"""Existing tests for users.py — their presence stops the reviewer from
flagging users.py for 'missing tests', while payments.py (no test) is flagged."""

from __future__ import annotations

import sqlite3

from app.users import create_user, get_user_by_id


def _memory_db() -> sqlite3.Connection:
    connection = sqlite3.connect(":memory:")
    connection.execute("CREATE TABLE users (id INTEGER PRIMARY KEY, name TEXT, email TEXT)")
    return connection


def test_create_and_get_user() -> None:
    connection = _memory_db()
    create_user(connection, "Ada", "ada@example.com")
    user = get_user_by_id(connection, 1)
    assert user is not None
    assert user["name"] == "Ada"


