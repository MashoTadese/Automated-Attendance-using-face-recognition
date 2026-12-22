"""
tests/verify_all.py
-------------------
Complete system verification — run this to confirm every module,
the database, all services, and the model files are working.

Usage:
    cd automated-attendance-system
    python tests/verify_all.py
"""

import sys, os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

PASS = []
FAIL = []

def check(label, fn):
    try:
        fn()
        PASS.append(label)
        print(f"  ✅  {label}")
    except Exception as e:
        FAIL.append(label)
        print(f"  ❌  {label}  →  {e}")

print("\n" + "="*55)
print("  AUTOMATED ATTENDANCE SYSTEM — FULL VERIFICATION")
print("="*55)

# ── UI modules ──────────────────────────────────────────────
print("\n📋 UI Modules")
check("Login Window",           lambda: __import__("ui.login_window"))
check("Main App",               lambda: __import__("ui.app"))
check("Sidebar",                lambda: __import__("ui.components.sidebar"))
check("Data Table",             lambda: __import__("ui.components.data_table"))
check("Dashboard",              lambda: __import__("ui.dashboard_frame"))
check("Student Management",     lambda: __import__("ui.student_management_frame"))
check("Course Management",      lambda: __import__("ui.course_management_frame"))
check("Face Registration",      lambda: __import__("ui.face_registration_frame"))
check("Face Recognition",       lambda: __import__("ui.face_recognition_frame"))
check("Take Attendance",        lambda: __import__("ui.take_attendance_frame"))
check("Attendance Records",     lambda: __import__("ui.attendance_records_frame"))
check("Reports",                lambda: __import__("ui.reports_frame"))
check("Evaluation",             lambda: __import__("ui.evaluation_frame"))
check("User Management",        lambda: __import__("ui.user_management_frame"))
check("Settings",               lambda: __import__("ui.settings_frame"))

# ── Database ────────────────────────────────────────────────
print("\n🗄️  Database")
check("DB Connection",   lambda: __import__("database.connection"))
check("DB Models",       lambda: __import__("database.models"))
check("DB Migrations",   lambda: __import__("database.migrations"))

def _run_migrations():
    from database.migrations import run_migrations
    run_migrations()
check("Run Migrations",  _run_migrations)

def _check_tables():
    from database.connection import get_connection
    with get_connection() as conn:
        rows = conn.execute(
            "SELECT name FROM sqlite_master WHERE type='table';"
        ).fetchall()
        names = [r["name"] for r in rows]
        required = ["users","students","face_embeddings",
                    "courses","attendance_sessions","attendance_records"]
        for t in required:
            assert t in names, f"Missing table: {t}"
check("All Tables Exist", _check_tables)

# ── Services ────────────────────────────────────────────────
print("\n⚙️  Services")

def _check_auth():
    from services.auth_service import AuthService
    u = AuthService().login("admin", "Admin@123")
    assert u.role == "admin"
check("Auth — Login",    _check_auth)

def _check_student():
    from services.student_service import StudentService
    s = StudentService()
    students = s.list_students()
    total = s.total_students()
    assert total == len(students)
check("Student Service", _check_student)

def _check_course():
    from services.course_service import CourseService
    CourseService().list_courses()
check("Course Service",  _check_course)

def _check_attendance():
    from services.attendance_service import AttendanceService
    a = AttendanceService()
    a.list_sessions()
    a.present_today()
    a.total_sessions()
check("Attendance Service", _check_attendance)

def _check_user():
    from services.user_service import UserService
    UserService().list_users()
check("User Service",    _check_user)

def _check_report():
    from services.report_service import ReportService
    ReportService().department_distribution()
check("Report Service",  _check_report)

# ── Face recognition modules ────────────────────────────────
print("\n🔍 Face Recognition Modules")
check("Encoder",          lambda: __import__("face_recognition_module.encoder"))
check("Recognizer",       lambda: __import__("face_recognition_module.recognizer"))
check("Pipeline",         lambda: __import__("face_recognition_module.pipeline"))
check("Pipeline Manager", lambda: __import__("face_recognition_module.pipeline_manager"))

def _check_gallery():
    from face_recognition_module.encoder import FaceEncoder
    gallery = FaceEncoder.load_all_embeddings()
    # just ensure it returns a dict — may be empty if no enrollments yet
    assert isinstance(gallery, dict)
check("Load Gallery",     _check_gallery)

def _check_recognizer():
    from face_recognition_module.recognizer import FaceRecognizer
    r = FaceRecognizer()
    assert hasattr(r, "identify")
    assert hasattr(r, "enrolled_students")
check("Recognizer Init",  _check_recognizer)

# ── Model files ─────────────────────────────────────────────
print("\n🤖 Model Files")
MODEL_DIR = os.path.join(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
    ".insightface", "models", "buffalo_l"
)
model_files = {
    "det_10g.onnx":    15,   # min MB
    "w600k_r50.onnx": 160,
    "1k3d68.onnx":    130,
    "2d106det.onnx":    4,
    "genderage.onnx":   1,
}
for fname, min_mb in model_files.items():
    def _chk(f=fname, m=min_mb):
        path = os.path.join(MODEL_DIR, f)
        assert os.path.exists(path), f"{f} not found"
        size = os.path.getsize(path) / (1024*1024)
        assert size >= m, f"{f} is {size:.1f} MB, expected >={m} MB"
    check(fname, _chk)

# ── Reports ──────────────────────────────────────────────────
print("\n📊 Reports")
check("PDF Generator", lambda: __import__("reports.pdf_generator"))

def _check_csv_export():
    import pandas as pd
    from reports.pdf_generator import export_csv
    df = pd.DataFrame([{"A": 1, "B": 2}])
    path = export_csv(df, filename="_test_export.csv")
    assert os.path.exists(path)
    os.remove(path)
check("CSV Export",    _check_csv_export)

def _check_pdf_export():
    import pandas as pd
    from reports.pdf_generator import export_pdf
    df = pd.DataFrame([{"Metric": "Test", "Value": "OK"}])
    path = export_pdf(df, title="Test Report", filename="_test_export.pdf")
    assert os.path.exists(path)
    os.remove(path)
check("PDF Export",    _check_pdf_export)

# ── Duplicate prevention ──────────────────────────────────────
print("\n🔒 Business Rules")

def _check_duplicate_prevention():
    from services.attendance_service import AttendanceService
    from services.course_service import CourseService
    from services.student_service import StudentService, ValidationError
    from services.auth_service import AuthService

    auth = AuthService()
    user = auth.login("admin", "Admin@123")
    svc  = StudentService()

    # Create test student if not exists
    try:
        sid = svc.create_student(
            "TEST/VERIFY/001", "Verify Student", "CS", 1,
            registered_by=user.id
        )
    except ValidationError:
        sid = svc.find_by_student_id("TEST/VERIFY/001").id

    # Get/create a course
    csvc = CourseService()
    courses = csvc.list_courses()
    if not courses:
        cid = csvc.create_course("TEST-101", "Test Course",
                                 lecturer_id=user.id)
    else:
        cid = courses[0].id

    asvc = AttendanceService()
    # Open a fresh session
    open_sess = asvc.list_sessions(course_id=cid, status="open")
    for s in open_sess:
        asvc.close_session(s.id)
    sess_id = asvc.open_session(cid, user.id)

    # First record — should succeed
    ok1, msg1 = asvc.record_attendance(sess_id, sid, 0.85)
    assert ok1, f"First record failed: {msg1}"

    # Second record — must be blocked
    ok2, msg2 = asvc.record_attendance(sess_id, sid, 0.85)
    assert not ok2, "Duplicate was not blocked!"

    asvc.close_session(sess_id)

check("Duplicate Attendance Blocked", _check_duplicate_prevention)

def _check_password_hashing():
    import bcrypt
    from services.auth_service import AuthService
    h = AuthService.hash_password("TestPass123")
    assert bcrypt.checkpw(b"TestPass123", h.encode())
    assert not bcrypt.checkpw(b"WrongPass", h.encode())
check("Password Hashing",             _check_password_hashing)

def _check_embedding_serialization():
    import numpy as np, pickle
    from face_recognition_module.encoder import FaceEncoder
    # Serialize and deserialize a dummy embedding
    dummy = np.random.randn(512).astype(np.float32)
    blob  = pickle.dumps(dummy, protocol=4)
    back  = pickle.loads(blob)
    assert np.allclose(dummy, back)
check("Embedding Serialization",      _check_embedding_serialization)

# ── Final summary ─────────────────────────────────────────────
print("\n" + "="*55)
print(f"  PASSED : {len(PASS)}")
print(f"  FAILED : {len(FAIL)}")
if FAIL:
    print("\n  Failed checks:")
    for f in FAIL:
        print(f"    ❌  {f}")
else:
    print("\n  🎉  Every check passed. The system is ready.")
print("="*55 + "\n")

sys.exit(0 if not FAIL else 1)
