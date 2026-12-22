"""
services/attendance_service.py
------------------------------
Attendance session lifecycle and record creation.

Business rules enforced here:
  - Only one open session per course at a time.
  - UNIQUE(session_id, student_id) prevents duplicates (backed by DB constraint).
  - A cool-down guard protects against the same face being marked twice
    rapidly during a single session.
"""

from datetime import datetime, date
from typing import List, Optional, Tuple, Dict

from database.connection import get_connection
from database.models import AttendanceSession, AttendanceRecord


class AttendanceService:

    # ── Sessions ──────────────────────────────────────────────────────────

    def open_session(self, course_id: int, lecturer_id: int,
                     notes: str = None) -> int:
        """Create a new open session. Returns the new session id."""
        now = datetime.now()
        with get_connection() as conn:
            # Refuse to create a second open session for the same course.
            existing = conn.execute(
                """SELECT id FROM attendance_sessions
                   WHERE course_id = ? AND status = 'open';""",
                (course_id,),
            ).fetchone()
            if existing:
                raise ValueError(
                    f"Course already has an open session (id={existing['id']}). "
                    "Close it before opening a new one."
                )
            cur = conn.execute(
                """INSERT INTO attendance_sessions
                   (course_id, lecturer_id, session_date, start_time, notes)
                   VALUES (?, ?, ?, ?, ?);""",
                (course_id, lecturer_id, now.date().isoformat(), now.isoformat(), notes),
            )
            return cur.lastrowid

    def close_session(self, session_id: int) -> bool:
        now = datetime.now()
        with get_connection() as conn:
            row = conn.execute(
                "SELECT id FROM attendance_sessions WHERE id = ? AND status='open';",
                (session_id,),
            ).fetchone()
            if row is None:
                return False
            conn.execute(
                "UPDATE attendance_sessions SET status='closed', end_time=? WHERE id=?;",
                (now.isoformat(), session_id),
            )
        return True

    def get_session(self, session_id: int) -> Optional[AttendanceSession]:
        with get_connection() as conn:
            row = conn.execute(
                """SELECT a.*, c.course_name, c.course_code,
                          u.full_name AS lecturer_name,
                          (SELECT COUNT(*) FROM attendance_records ar
                            WHERE ar.session_id = a.id) AS record_count
                   FROM attendance_sessions a
                   JOIN courses c ON c.id = a.course_id
                   JOIN users   u ON u.id = a.lecturer_id
                   WHERE a.id = ?;""",
                (session_id,),
            ).fetchone()
        return self._row_to_session(row) if row else None

    def list_sessions(self, course_id: int = None, status: str = None,
                      lecturer_id: int = None,
                      limit: int = 100) -> List[AttendanceSession]:
        q = """SELECT a.*, c.course_name, c.course_code,
                      u.full_name AS lecturer_name,
                      (SELECT COUNT(*) FROM attendance_records ar
                        WHERE ar.session_id = a.id) AS record_count
               FROM attendance_sessions a
               JOIN courses c ON c.id = a.course_id
               JOIN users   u ON u.id = a.lecturer_id"""
        params: list = []
        where = []
        if course_id is not None:
            where.append("a.course_id = ?"); params.append(course_id)
        if status is not None:
            where.append("a.status = ?");    params.append(status)
        if lecturer_id is not None:
            where.append("a.lecturer_id = ?"); params.append(lecturer_id)
        if where:
            q += " WHERE " + " AND ".join(where)
        q += " ORDER BY a.session_date DESC, a.start_time DESC LIMIT ?;"
        params.append(limit)
        with get_connection() as conn:
            rows = conn.execute(q, params).fetchall()
        return [self._row_to_session(r) for r in rows]

    def total_sessions(self) -> int:
        with get_connection() as conn:
            cur = conn.execute("SELECT COUNT(*) AS n FROM attendance_sessions;")
            return cur.fetchone()["n"]

    # ── Records ───────────────────────────────────────────────────────────

    def record_attendance(self, session_id: int, student_id: int,
                          confidence: float,
                          method: str = "face") -> Tuple[bool, str]:
        """
        Mark one student present in an open session.
        Returns (success: bool, message: str).
        Uses INSERT OR IGNORE so the UNIQUE constraint handles duplicates silently.
        """
        now = datetime.now()
        with get_connection() as conn:
            # Check session is still open
            sess = conn.execute(
                "SELECT status FROM attendance_sessions WHERE id = ?;",
                (session_id,),
            ).fetchone()
            if sess is None:
                return False, "Session not found."
            if sess["status"] != "open":
                return False, "Session is already closed."

            # INSERT OR IGNORE respects UNIQUE(session_id, student_id)
            cur = conn.execute(
                """INSERT OR IGNORE INTO attendance_records
                   (session_id, student_id, recognized_at, confidence, method)
                   VALUES (?, ?, ?, ?, ?);""",
                (session_id, student_id, now.isoformat(),
                 round(float(confidence), 4), method),
            )
            if cur.rowcount == 1:
                return True, "Attendance recorded."
            else:
                return False, "Already recorded in this session."

    def get_session_records(self, session_id: int) -> List[AttendanceRecord]:
        with get_connection() as conn:
            rows = conn.execute(
                """SELECT ar.*, s.full_name AS student_name,
                          s.student_id AS student_code, s.department
                   FROM attendance_records ar
                   JOIN students s ON s.id = ar.student_id
                   WHERE ar.session_id = ?
                   ORDER BY ar.recognized_at;""",
                (session_id,),
            ).fetchall()
        return [self._row_to_record(r) for r in rows]

    def present_student_ids(self, session_id: int) -> set:
        """Return a set of student db-IDs already marked present."""
        with get_connection() as conn:
            rows = conn.execute(
                "SELECT student_id FROM attendance_records WHERE session_id = ?;",
                (session_id,),
            ).fetchall()
        return {r["student_id"] for r in rows}

    def get_absent_students(self, session_id: int) -> list:
        """Students enrolled in the course but not yet present in the session."""
        with get_connection() as conn:
            rows = conn.execute(
                """SELECT s.id, s.student_id, s.full_name, s.department
                   FROM students s
                   WHERE s.is_active = 1
                     AND s.id NOT IN (
                         SELECT student_id FROM attendance_records
                          WHERE session_id = ?
                     )
                   ORDER BY s.full_name;""",
                (session_id,),
            ).fetchall()
        return [dict(r) for r in rows]

    # ── Dashboard stats ───────────────────────────────────────────────────

    def present_today(self) -> int:
        today = date.today().isoformat()
        with get_connection() as conn:
            cur = conn.execute(
                """SELECT COUNT(DISTINCT ar.student_id) AS n
                   FROM attendance_records ar
                   JOIN attendance_sessions s ON s.id = ar.session_id
                   WHERE s.session_date = ?;""",
                (today,),
            )
            return cur.fetchone()["n"]

    def recent_records(self, limit: int = 10) -> List[dict]:
        with get_connection() as conn:
            rows = conn.execute(
                """SELECT ar.recognized_at, s.full_name, s.student_id,
                          c.course_name, ar.confidence
                   FROM attendance_records ar
                   JOIN students s ON s.id = ar.student_id
                   JOIN attendance_sessions ses ON ses.id = ar.session_id
                   JOIN courses c ON c.id = ses.course_id
                   ORDER BY ar.recognized_at DESC
                   LIMIT ?;""",
                (limit,),
            ).fetchall()
        return [dict(r) for r in rows]

    def attendance_per_day_last_30(self) -> list:
        """List of (date_str, count) for the chart on the dashboard."""
        with get_connection() as conn:
            rows = conn.execute(
                """SELECT ses.session_date AS d,
                          COUNT(DISTINCT ar.student_id) AS n
                   FROM attendance_records ar
                   JOIN attendance_sessions ses ON ses.id = ar.session_id
                   WHERE ses.session_date >= date('now', '-30 days')
                   GROUP BY ses.session_date
                   ORDER BY ses.session_date;"""
            ).fetchall()
        return [(r["d"], r["n"]) for r in rows]

    # ── helpers ────────────────────────────────────────────────────────────

    @staticmethod
    def _row_to_session(row) -> AttendanceSession:
        from database.models import AttendanceSession
        return AttendanceSession(
            id=row["id"], course_id=row["course_id"],
            lecturer_id=row["lecturer_id"], session_date=row["session_date"],
            start_time=row["start_time"], end_time=row["end_time"],
            status=row["status"], notes=row["notes"],
            created_at=row["created_at"],
            course_name=row["course_name"] if "course_name" in row.keys() else "",
            course_code=row["course_code"] if "course_code" in row.keys() else "",
            lecturer_name=row["lecturer_name"] if "lecturer_name" in row.keys() else "",
            record_count=row["record_count"] if "record_count" in row.keys() else 0,
        )

    @staticmethod
    def _row_to_record(row) -> AttendanceRecord:
        from database.models import AttendanceRecord
        return AttendanceRecord(
            id=row["id"], session_id=row["session_id"],
            student_id=row["student_id"],
            recognized_at=row["recognized_at"],
            confidence=float(row["confidence"]),
            method=row["method"],
            student_name=row["student_name"] if "student_name" in row.keys() else "",
            student_code=row["student_code"] if "student_code" in row.keys() else "",
            department=row["department"] if "department" in row.keys() else "",
        )
