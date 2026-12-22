"""
database/connection.py
----------------------
SQLite connection manager.

Every service asks get_connection() for a connection; this module
centralises the path, foreign-key enforcement, and row_factory.
"""

import sqlite3
from contextlib import contextmanager

from config.settings import DATABASE_PATH

import os


def _ensure_dir():
    os.makedirs(os.path.dirname(DATABASE_PATH), exist_ok=True)


@contextmanager
def get_connection():
    """
    Yields a sqlite3 connection with:
      - dict rows (access columns by name)
      - foreign keys ON (SQLite has them OFF by default!)
    Commits on success, rolls back on error.
    """
    _ensure_dir()
    conn = sqlite3.connect(DATABASE_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def db_exists() -> bool:
    return os.path.exists(DATABASE_PATH)
