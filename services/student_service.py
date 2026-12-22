"""
services/student_service.py
--------------------------
All CRUD (Create/Read/Update/Delete) for student records,
plus the name lookup the recognition pipeline needs.
"""

from typing import List, Optional

from database.connection import get_connection
from database.models import Student
from face_recognition_module.encoder import FaceEncoder


class ValidationError(Exception):
    pass


class StudentService:

    # ── CREATE ────────────────────────────────────────────────────────────

    def create_student(self, student_id: str, full_name: str, department: str,
                       year: int, section: str = None, email: str = None,
                       phone: str = None, registered_by: int = None) -> int:
        """Insert a new student. Returns the new database id."""
        student_id = (student_id or "").strip()
        full_name  = (full_name or "").strip()
        department = (department or "").strip()

        if not student_id:
            raise ValidationError("Student ID is required.")
        if not full_name:
            raise ValidationError("Full name is required.")
        if not department:
            raise ValidationError("Department is required.")
        if not isinstance(year, int) or not (1 <= year <= 8):
            raise ValidationError("Year must be an integer from 1 to 8.")

        with get_connection() as conn:
            dup = conn.execute(
                "SELECT 1 FROM students WHERE student_id = ?;", (student_id,)
            ).fetchone()
            if dup:
                raise ValidationError(f"Student ID '{student_id}' already exists.")
            cur = conn.execute(
                """INSERT INTO students
                   (student_id, full_name, department, year, section,
                    email, phone, registered_by)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?);""",
                (student_id, full_name, department, year, section, email,
                 phone, registered_by),
            )
            return cur.lastrowid

    # ── READ ──────────────────────────────────────────────────────────────

    def get_student(self, student_db_id: int) -> Optional[Student]:
        with get_connection() as conn:
            row = conn.execute(
                """SELECT s.*,
                          (SELECT COUNT(*) FROM face_embeddings fe
                            WHERE fe.student_id = s.id) AS emb_count
                   FROM students s WHERE s.id = ?;""",
                (student_db_id,),
            ).fetchone()
        return self._row_to_student(row) if row else None

    def find_by_student_id(self, student_code: str) -> Optional[Student]:
        with get_connection() as conn:
            row = conn.execute(
                "SELECT * FROM students WHERE student_id = ?;", (student_code,)
            ).fetchone()
        if row is None:
            return None
        return self._row_to_student_with_count(row, 0)

    def list_students(self, search: str = None, active_only: bool = True) -> List[Student]:
        """
        List all students, optionally filtered by a search string that
        matches student ID, name, or department (case-insensitive).
        """
        query = """SELECT s.*,
                          (SELECT COUNT(*) FROM face_embeddings fe
                            WHERE fe.student_id = s.id) AS emb_count
                   FROM students s"""
        params: list = []
        where = []

        if active_only:
            where.append("s.is_active = 1")
        if search and search.strip():
            like = f"%{search.strip()}%"
            where.append("(s.student_id LIKE ? OR s.full_name LIKE ? OR s.department LIKE ?)")
            params += [like, like, like]

        if where:
            query += " WHERE " + " AND ".join(where)
        query += " ORDER BY s.full_name COLLATE NOCASE;"

        with get_connection() as conn:
            rows = conn.execute(query, params).fetchall()
        return [self._row_to_student(r) for r in rows]

    def name_lookup(self) -> dict:
        """{student_db_id: (full_name, student_id)} — for fast frame labels."""
        with get_connection() as conn:
            rows = conn.execute(
                "SELECT id, full_name, student_id FROM students WHERE is_active = 1;"
            ).fetchall()
        return {r["id"]: (r["full_name"], r["student_id"]) for r in rows}

    def total_students(self) -> int:
        with get_connection() as conn:
            cur = conn.execute("SELECT COUNT(*) AS n FROM students WHERE is_active = 1;")
            return cur.fetchone()["n"]

    def students_without_embeddings(self) -> List[Student]:
        with get_connection() as conn:
            rows = conn.execute(
                """SELECT s.*,
                          (SELECT COUNT(*) FROM face_embeddings fe
                            WHERE fe.student_id = s.id) AS emb_count
                   FROM students s
                   WHERE s.is_active = 1
                     AND NOT EXISTS (SELECT 1 FROM face_embeddings fe
                                       WHERE fe.student_id = s.id)
                   ORDER BY s.full_name;"""
            ).fetchall()
        return [self._row_to_student(r) for r in rows]

    # ── UPDATE ────────────────────────────────────────────────────────────

    def update_student(self, student_db_id: int, **fields):
        """Update any editable fields present in `fields` (dict of column → value)."""
        allowed = {"full_name", "department", "year", "section",
                   "email", "phone", "is_active"}
        updates = {k: v for k, v in fields.items() if k in allowed}
        if not updates:
            return
        if "year" in updates and not (1 <= int(updates["year"]) <= 8):
            raise ValidationError("Year must be between 1 and 8.")

        set_clause = ", ".join(f"{k} = ?" for k in updates)
        params = list(updates.values()) + [student_db_id]
        with get_connection() as conn:
            conn.execute(
                f"UPDATE students SET {set_clause} WHERE id = ?;", params
            )

    # ── DELETE (soft + biometric wipe) ────────────────────────────────────

    def delete_student(self, student_db_id: int, hard: bool = False) -> bool:
        """
        Default: soft delete (is_active = 0) AND full removal of all
        stored embeddings, honouring the participant's biometric data
        removal right. Hard delete removes the row entirely.
        """
        with get_connection() as conn:
            row = conn.execute(
                "SELECT 1 FROM students WHERE id = ?;", (student_db_id,)
            ).fetchone()
            if row is None:
                return False
            if hard:
                conn.execute(
                    "DELETE FROM students WHERE id = ?;", (student_db_id,)
                )
            else:
                conn.execute(
                    "UPDATE students SET is_active = 0 WHERE id = ?;",
                    (student_db_id,),
                )
        # Remove biometric data in both cases.
        FaceEncoder.delete_embeddings_for_student(student_db_id)
        return True

    # ── helpers ────────────────────────────────────────────────────────────

    @staticmethod
    def _row_to_student(row) -> Student:
        return Student(
            id=row["id"],
            student_id=row["student_id"],
            full_name=row["full_name"],
            department=row["department"],
            year=row["year"],
            section=row["section"],
            email=row["email"],
            phone=row["phone"],
            is_active=bool(row["is_active"]),
            registered_by=row["registered_by"],
            created_at=row["created_at"],
            has_embedding=row["emb_count"] > 0,
        )

    @staticmethod
    def _row_to_student_with_count(row, count) -> Student:
        return Student(
            id=row["id"], student_id=row["student_id"], full_name=row["full_name"],
            department=row["department"], year=row["year"], section=row["section"],
            email=row["email"], phone=row["phone"], is_active=bool(row["is_active"]),
            registered_by=row["registered_by"], created_at=row["created_at"],
            has_embedding=count > 0,
        )
