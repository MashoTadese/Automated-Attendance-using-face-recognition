"""
database/migrations.py
---------------------
Creates every table in the SQLite database, with:
  - primary keys, foreign keys, and CHECK constraints
  - UNIQUE(session_id, student_id) preventing duplicate attendance
  - a default admin user seeded on creation

Run directly (python -m database.migrations) or via main.py.
"""

import bcrypt
from datetime import datetime

from config.settings import (
    DATABASE_PATH,
    DEFAULT_ADMIN_USERNAME,
    DEFAULT_ADMIN_PASSWORD,
    BCRYPT_ROUNDS,
)
from database.connection import get_connection

SCHEMA_VERSION = 1

# ── Table DDL ──────────────────────────────────────────────────────────────────

SQL_USERS = """
CREATE TABLE IF NOT EXISTS users (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    username      TEXT NOT NULL UNIQUE COLLATE NOCASE,
    password_hash TEXT NOT NULL,
    full_name     TEXT NOT NULL,
    role          TEXT NOT NULL CHECK (role IN ('admin', 'lecturer')),
    email         TEXT,
    is_active     INTEGER NOT NULL DEFAULT 1,
    created_at    DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP
);
"""

SQL_STUDENTS = """
CREATE TABLE IF NOT EXISTS students (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    student_id    TEXT NOT NULL UNIQUE,
    full_name     TEXT NOT NULL,
    department    TEXT NOT NULL,
    year          INTEGER NOT NULL CHECK (year BETWEEN 1 AND 8),
    section       TEXT,
    email         TEXT,
    phone         TEXT,
    is_active     INTEGER NOT NULL DEFAULT 1,
    registered_by INTEGER REFERENCES users(id) ON DELETE SET NULL,
    created_at    DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP
);
"""

SQL_EMBEDDINGS = """
CREATE TABLE IF NOT EXISTS face_embeddings (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    student_id INTEGER NOT NULL REFERENCES students(id) ON DELETE CASCADE,
    embedding  BLOB NOT NULL,
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP
);
"""

SQL_COURSES = """
CREATE TABLE IF NOT EXISTS courses (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    course_code TEXT NOT NULL UNIQUE,
    course_name TEXT NOT NULL,
    department  TEXT,
    lecturer_id INTEGER REFERENCES users(id) ON DELETE SET NULL,
    is_active   INTEGER NOT NULL DEFAULT 1,
    created_at  DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP
);
"""

SQL_SESSIONS = """
CREATE TABLE IF NOT EXISTS attendance_sessions (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    course_id   INTEGER NOT NULL REFERENCES courses(id) ON DELETE CASCADE,
    lecturer_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    session_date DATE NOT NULL,
    start_time  DATETIME NOT NULL,
    end_time    DATETIME,
    status      TEXT NOT NULL DEFAULT 'open' CHECK (status IN ('open', 'closed')),
    notes       TEXT,
    created_at  DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP
);
"""

SQL_RECORDS = """
CREATE TABLE IF NOT EXISTS attendance_records (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    session_id    INTEGER NOT NULL REFERENCES attendance_sessions(id) ON DELETE CASCADE,
    student_id    INTEGER NOT NULL REFERENCES students(id) ON DELETE CASCADE,
    recognized_at DATETIME NOT NULL,
    confidence    REAL NOT NULL CHECK (confidence >= 0 AND confidence <= 1),
    method        TEXT NOT NULL DEFAULT 'face' CHECK (method IN ('face', 'manual')),
    UNIQUE (session_id, student_id)      -- one record per student per session
);
"""

# Helpful indexes for common queries
SQL_INDEXES = [
    "CREATE INDEX IF NOT EXISTS idx_students_student_id ON students(student_id);",
    "CREATE INDEX IF NOT EXISTS idx_embeddings_student ON face_embeddings(student_id);",
    "CREATE INDEX IF NOT EXISTS idx_records_session ON attendance_records(session_id);",
    "CREATE INDEX IF NOT EXISTS idx_records_student ON attendance_records(student_id);",
    "CREATE INDEX IF NOT EXISTS idx_sessions_course ON attendance_sessions(course_id);",
    "CREATE INDEX IF NOT EXISTS idx_sessions_date ON attendance_sessions(session_date);",
]


def run_migrations():
    """Create all tables (idempotent — safe to run every startup) and seed admin."""
    with get_connection() as conn:
        conn.executescript(SQL_USERS)
        conn.executescript(SQL_STUDENTS)
        conn.executescript(SQL_EMBEDDINGS)
        conn.executescript(SQL_COURSES)
        conn.executescript(SQL_SESSIONS)
        conn.executescript(SQL_RECORDS)
        for idx_sql in SQL_INDEXES:
            conn.execute(idx_sql)

        # Seed the default administrator only if no admin exists yet.
        cur = conn.execute("SELECT COUNT(*) AS n FROM users WHERE role='admin';")
        if cur.fetchone()["n"] == 0:
            pw_hash = bcrypt.hashpw(
                DEFAULT_ADMIN_PASSWORD.encode("utf-8"),
                bcrypt.gensalt(rounds=BCRYPT_ROUNDS),
            ).decode("utf-8")
            conn.execute(
                """INSERT INTO users (username, password_hash, full_name, role, email)
                   VALUES (?, ?, ?, 'admin', NULL);""",
                (DEFAULT_ADMIN_USERNAME, pw_hash, "System Administrator"),
            )
            print(f"[migrations] Default admin '{DEFAULT_ADMIN_USERNAME}' created.")
        else:
            print("[migrations] Admin user already exists.")

        # A schema-version marker for future upgrades
        conn.execute(
            "CREATE TABLE IF NOT EXISTS schema_info (key TEXT PRIMARY KEY, value TEXT);"
        )
        conn.execute(
            "INSERT OR REPLACE INTO schema_info (key, value) VALUES ('version', ?);",
            (str(SCHEMA_VERSION),),
        )
        print(f"[migrations] Schema version {SCHEMA_VERSION} ready at {DATABASE_PATH}")


if __name__ == "__main__":
    run_migrations()
