"""
tests/check_recent_changes.py
-----------------------------
Verifies all recent changes are correctly in place.
"""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

PASS = []
FAIL = []

def check(label, fn):
    try:
        fn()
        PASS.append(label)
        print(f"  OK  {label}")
    except Exception as e:
        FAIL.append(label)
        print(f"  FAIL  {label} -> {e}")

print("\n=== CHECKING RECENT CHANGES ===\n")

# 1. Face registration uses pipeline_manager
print("1. Face Registration")
def _fr_uses_manager():
    import ui.face_registration_frame as m
    src = open(m.__file__, encoding="utf-8").read()
    assert "pipeline_manager" in src
    assert "_load_pipeline" not in src
    assert "time.sleep(0.01)" in src

check("Uses shared pipeline_manager (no own loader)", _fr_uses_manager)

# 2. Student management has inline delete
print("\n2. Student Management")
def _sm_inline_delete():
    import ui.student_management_frame as m
    src = open(m.__file__, encoding="utf-8").read()
    assert "hard=True" in src
    assert "_confirm_delete" in src
    assert '"action"' in src

check("Inline delete column in table", _sm_inline_delete)

def _sm_hard_delete():
    from services.student_service import StudentService, ValidationError
    from services.auth_service import AuthService
    svc  = StudentService()
    user = AuthService().login("admin", "Admin@123")
    try:
        sid = svc.create_student("TEST/CHK/001", "Check Delete", "CS", 1,
                                  registered_by=user.id)
    except ValidationError:
        sid = svc.find_by_student_id("TEST/CHK/001").id
    result = svc.delete_student(sid, hard=True)
    assert result is True
    gone = svc.find_by_student_id("TEST/CHK/001")
    assert gone is None

check("Hard delete permanently removes student", _sm_hard_delete)

# 3. User management
print("\n3. User Management")
def _um_all_methods():
    import ui.user_management_frame as m
    src = open(m.__file__, encoding="utf-8").read()
    assert "_delete_user" in src
    assert "_toggle_active" in src
    assert "activate_user" in src
    assert "_reset_password" in src
    assert "Edit Information" in src

check("All CRUD actions present in UI", _um_all_methods)

def _um_service_methods():
    from services.user_service import UserService
    svc = UserService()
    for method in ["create_user","update_user","delete_user",
                   "deactivate_user","activate_user","admin_reset_password"]:
        assert hasattr(svc, method), f"Missing: {method}"

check("All 6 user service methods present", _um_service_methods)

def _um_activate_cycle():
    from services.user_service import UserService
    from services.auth_service import AuthService
    svc   = UserService()
    admin = AuthService().login("admin", "Admin@123")
    uid   = svc.create_user("tmp_check99", "Tmp@Pass1", "Tmp User", "lecturer")
    svc.deactivate_user(uid)
    u = svc.get_user(uid)
    assert not u.is_active
    svc.activate_user(uid)
    u = svc.get_user(uid)
    assert u.is_active
    svc.delete_user(uid, admin.id)

check("Activate / Deactivate cycle works", _um_activate_cycle)

# 4. Pipeline manager
print("\n4. Pipeline Manager")
def _pm_singleton():
    from face_recognition_module.pipeline_manager import pipeline_manager as pm1
    from face_recognition_module.pipeline_manager import pipeline_manager as pm2
    assert pm1 is pm2

check("Single shared instance (singleton)", _pm_singleton)

def _pm_methods():
    from face_recognition_module.pipeline_manager import pipeline_manager
    for m in ["start_loading", "refresh_gallery", "enrolled_count",
              "ready", "loading"]:
        assert hasattr(pipeline_manager, m), f"Missing: {m}"

check("All pipeline_manager methods present", _pm_methods)

# 5. Recognition settings
print("\n5. Recognition Settings")
def _threshold():
    from config.settings import RECOGNITION_THRESHOLD, ENROLLMENT_SAMPLE_COUNT
    assert RECOGNITION_THRESHOLD >= 0.50, \
        f"Threshold {RECOGNITION_THRESHOLD} still too low (need >= 0.50)"
    assert ENROLLMENT_SAMPLE_COUNT >= 10, \
        f"Sample count {ENROLLMENT_SAMPLE_COUNT} still too low (need >= 10)"

check(f"Threshold >= 0.50 and samples >= 10", _threshold)

# 6. Take attendance performance
print("\n6. Take Attendance Performance")
def _ta_perf():
    import ui.take_attendance_frame as m
    src = open(m.__file__, encoding="utf-8").read()
    assert "frame_count % 4" in src, "Skip-frame missing"
    assert "recog_running" in src,   "Background thread flag missing"
    assert "time.sleep(0.01)" in src,"Fast sleep missing"

check("Skip-frame + background recognition thread", _ta_perf)

# 7. Detection size (performance)
print("\n7. Detection Size")
def _det_size():
    from config.settings import FACE_DET_SIZE
    assert FACE_DET_SIZE[0] <= 320, \
        f"Detection size {FACE_DET_SIZE} still large (should be 320x320)"

check("Detection size reduced to 320x320 for speed", _det_size)

# 8. Camera opens immediately in all 3 pages
print("\n8. Camera Opens Immediately")
def _immediate_cam():
    import ui.take_attendance_frame as ta
    import ui.face_recognition_frame as fr
    src_ta = open(ta.__file__, encoding="utf-8").read()
    src_fr = open(fr.__file__, encoding="utf-8").read()
    assert "Loading model" in src_ta,              "Missing loading overlay in take_attendance"
    assert "Loading recognition model" in src_fr,  "Missing loading overlay in face_recognition"

check("All camera pages show overlay while model loads", _immediate_cam)

# Summary
print("\n" + "="*50)
print(f"  PASSED : {len(PASS)}")
print(f"  FAILED : {len(FAIL)}")
if FAIL:
    print("\n  Failed:")
    for f in FAIL:
        print(f"    FAIL  {f}")
else:
    print("\n  All recent changes verified correctly.")
print("="*50 + "\n")
sys.exit(0 if not FAIL else 1)
