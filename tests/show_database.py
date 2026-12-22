"""
Show all database table contents.
Run: python tests/show_database.py
"""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from database.connection import get_connection

print("\n=== DATABASE CONTENTS ===\n")

with get_connection() as conn:
    tables = conn.execute(
        "SELECT name FROM sqlite_master WHERE type='table' ORDER BY name"
    ).fetchall()

    for t in tables:
        name  = t["name"]
        count = conn.execute(
            f"SELECT COUNT(*) as n FROM {name}"
        ).fetchone()["n"]
        print(f"  Table: {name:<30} {count} row(s)")

print()

# Show students
print("=== STUDENTS ===")
with get_connection() as conn:
    rows = conn.execute(
        "SELECT student_id, full_name, department, year, is_active FROM students"
    ).fetchall()
    if rows:
        print(f"  {'Student ID':<20} {'Name':<25} {'Dept':<20} Year  Active")
        print("  " + "-"*75)
        for r in rows:
            print(f"  {r['student_id']:<20} {r['full_name']:<25} "
                  f"{r['department']:<20} {r['year']}     {r['is_active']}")
    else:
        print("  No students yet.")

# Show attendance records
print("\n=== RECENT ATTENDANCE ===")
with get_connection() as conn:
    rows = conn.execute("""
        SELECT s.full_name, s.student_id, ar.recognized_at, ar.confidence
        FROM attendance_records ar
        JOIN students s ON s.id = ar.student_id
        ORDER BY ar.recognized_at DESC LIMIT 10
    """).fetchall()
    if rows:
        print(f"  {'Name':<25} {'ID':<20} {'Time':<22} Confidence")
        print("  " + "-"*75)
        for r in rows:
            print(f"  {r['full_name']:<25} {r['student_id']:<20} "
                  f"{str(r['recognized_at'])[:19]:<22} "
                  f"{r['confidence']:.0%}")
    else:
        print("  No attendance records yet.")

print()
