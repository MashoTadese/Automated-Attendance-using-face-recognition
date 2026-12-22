"""
services/report_service.py
--------------------------
Aggregates data for all report types using Pandas.
Returns DataFrames ready for display, charting, or export.
"""

from datetime import date, timedelta
from typing import Optional
import pandas as pd

from database.connection import get_connection


class ReportService:

    @staticmethod
    def _query_df(sql: str, params: list = None) -> pd.DataFrame:
        with get_connection() as conn:
            import sqlite3
            conn2 = sqlite3.connect(str(__import__("config.settings", fromlist=["DATABASE_PATH"]).DATABASE_PATH))
            conn2.row_factory = sqlite3.Row
            df = pd.read_sql_query(sql, conn2, params=params)
            conn2.close()
        return df

    # ── Core query ────────────────────────────────────────────────────────

    @staticmethod
    def _base_query() -> str:
        return """
            SELECT
                s.student_id        AS "Student ID",
                s.full_name         AS "Student Name",
                s.department        AS "Department",
                c.course_code       AS "Course Code",
                c.course_name       AS "Course Name",
                ses.session_date    AS "Date",
                ar.recognized_at    AS "Time",
                ROUND(ar.confidence * 100, 1) AS "Confidence %",
                ar.method           AS "Method"
            FROM attendance_records ar
            JOIN attendance_sessions ses ON ses.id = ar.session_id
            JOIN students s             ON s.id  = ar.student_id
            JOIN courses  c             ON c.id  = ses.course_id
        """

    def daily_report(self, report_date: date = None) -> pd.DataFrame:
        d = (report_date or date.today()).isoformat()
        sql = self._base_query() + " WHERE ses.session_date = ? ORDER BY ar.recognized_at;"
        return self._query_df(sql, [d])

    def weekly_report(self, week_start: date = None) -> pd.DataFrame:
        start = week_start or (date.today() - timedelta(days=date.today().weekday()))
        end   = start + timedelta(days=6)
        sql = self._base_query() + " WHERE ses.session_date BETWEEN ? AND ? ORDER BY ses.session_date, ar.recognized_at;"
        return self._query_df(sql, [start.isoformat(), end.isoformat()])

    def monthly_report(self, year: int = None, month: int = None) -> pd.DataFrame:
        today = date.today()
        y = year or today.year
        m = month or today.month
        prefix = f"{y}-{m:02d}"
        sql = self._base_query() + " WHERE ses.session_date LIKE ? ORDER BY ses.session_date;"
        return self._query_df(sql, [f"{prefix}%"])

    def student_report(self, student_id: int) -> pd.DataFrame:
        sql = self._base_query() + " WHERE s.id = ? ORDER BY ses.session_date;"
        return self._query_df(sql, [student_id])

    def course_report(self, course_id: int) -> pd.DataFrame:
        sql = self._base_query() + " WHERE c.id = ? ORDER BY ses.session_date, ar.recognized_at;"
        return self._query_df(sql, [course_id])

    # ── Summary statistics ─────────────────────────────────────────────────

    def attendance_percentage(self, course_id: int) -> pd.DataFrame:
        """
        Per-student attendance rate for one course.
        Returns columns: Student ID, Name, Sessions Present, Total Sessions, Percentage.
        """
        sql = """
            SELECT
                s.student_id AS "Student ID",
                s.full_name  AS "Student Name",
                s.department AS "Department",
                COUNT(ar.id) AS "Sessions Present",
                (SELECT COUNT(*) FROM attendance_sessions ses2
                  WHERE ses2.course_id = ?) AS "Total Sessions",
                ROUND(COUNT(ar.id) * 100.0 /
                    MAX(1, (SELECT COUNT(*) FROM attendance_sessions ses3
                             WHERE ses3.course_id = ?)), 1) AS "Attendance %"
            FROM students s
            LEFT JOIN attendance_records ar ON ar.student_id = s.id
            LEFT JOIN attendance_sessions ses ON ses.id = ar.session_id
                AND ses.course_id = ?
            WHERE s.is_active = 1
            GROUP BY s.id
            ORDER BY "Attendance %" DESC;
        """
        return self._query_df(sql, [course_id, course_id, course_id])

    def session_summary(self, session_id: int) -> dict:
        """Present / absent counts for one session."""
        with get_connection() as conn:
            present = conn.execute(
                "SELECT COUNT(*) AS n FROM attendance_records WHERE session_id = ?;",
                (session_id,),
            ).fetchone()["n"]
            total = conn.execute(
                "SELECT COUNT(*) AS n FROM students WHERE is_active = 1;"
            ).fetchone()["n"]
        return {
            "present": present,
            "absent": max(0, total - present),
            "total": total,
            "percentage": round(present / total * 100, 1) if total else 0,
        }

    # ── Chart data ────────────────────────────────────────────────────────

    def daily_counts_last_n(self, n: int = 30) -> pd.DataFrame:
        sql = """
            SELECT ses.session_date AS date,
                   COUNT(DISTINCT ar.student_id) AS count
            FROM attendance_records ar
            JOIN attendance_sessions ses ON ses.id = ar.session_id
            WHERE ses.session_date >= date('now', ?)
            GROUP BY ses.session_date
            ORDER BY ses.session_date;
        """
        return self._query_df(sql, [f"-{n} days"])

    def department_distribution(self) -> pd.DataFrame:
        sql = """
            SELECT department, COUNT(*) AS count
            FROM students WHERE is_active = 1
            GROUP BY department ORDER BY count DESC;
        """
        return self._query_df(sql)
