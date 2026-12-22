"""
services/course_service.py
-------------------------
CRUD for courses. A lecturer only sees/uses their own courses;
admins see everything.
"""

from typing import List, Optional

from database.connection import get_connection
from database.models import Course


class CourseService:

    def create_course(self, course_code: str, course_name: str,
                      department: str = None, lecturer_id: int = None) -> int:
        code = (course_code or "").strip().upper()
        name = (course_name or "").strip()
        if not code:
            raise ValueError("Course code is required.")
        if not name:
            raise ValueError("Course name is required.")

        with get_connection() as conn:
            dup = conn.execute(
                "SELECT 1 FROM courses WHERE course_code = ?;", (code,)
            ).fetchone()
            if dup:
                raise ValueError(f"Course code '{code}' already exists.")
            cur = conn.execute(
                "INSERT INTO courses (course_code, course_name, department, lecturer_id) "
                "VALUES (?, ?, ?, ?);",
                (code, name, department, lecturer_id),
            )
            return cur.lastrowid

    def list_courses(self, lecturer_id: int = None) -> List[Course]:
        """
        All courses, or only those belonging to one lecturer.
        Includes the lecturer's full name for display.
        """
        query = """SELECT c.*, u.full_name AS lecturer_name
                   FROM courses c
                   LEFT JOIN users u ON u.id = c.lecturer_id
                   WHERE c.is_active = 1"""
        params: list = []
        if lecturer_id is not None:
            query += " AND c.lecturer_id = ?"
            params.append(lecturer_id)
        query += " ORDER BY c.course_code;"
        with get_connection() as conn:
            rows = conn.execute(query, params).fetchall()
        return [
            Course(
                id=r["id"], course_code=r["course_code"],
                course_name=r["course_name"], department=r["department"],
                lecturer_id=r["lecturer_id"], is_active=bool(r["is_active"]),
                created_at=r["created_at"],
            )
            for r in rows
        ]

    def get_course(self, course_id: int) -> Optional[Course]:
        with get_connection() as conn:
            row = conn.execute(
                "SELECT * FROM courses WHERE id = ?;", (course_id,)
            ).fetchone()
        if not row:
            return None
        return Course(
            id=row["id"], course_code=row["course_code"],
            course_name=row["course_name"], department=row["department"],
            lecturer_id=row["lecturer_id"], is_active=bool(row["is_active"]),
            created_at=row["created_at"],
        )

    def update_course(self, course_id: int, **fields):
        allowed = {"course_name", "department", "lecturer_id", "is_active"}
        updates = {k: v for k, v in fields.items() if k in allowed}
        if not updates:
            return
        set_clause = ", ".join(f"{k} = ?" for k in updates)
        params = list(updates.values()) + [course_id]
        with get_connection() as conn:
            conn.execute(f"UPDATE courses SET {set_clause} WHERE id = ?;", params)

    def delete_course(self, course_id: int) -> bool:
        """Soft delete — attendance history must stay intact."""
        with get_connection() as conn:
            row = conn.execute(
                "SELECT 1 FROM courses WHERE id = ?;", (course_id,)
            ).fetchone()
            if row is None:
                return False
            conn.execute("UPDATE courses SET is_active = 0 WHERE id = ?;", (course_id,))
        return True

    def total_courses(self) -> int:
        with get_connection() as conn:
            cur = conn.execute(
                "SELECT COUNT(*) AS n FROM courses WHERE is_active = 1;"
            )
            return cur.fetchone()["n"]
