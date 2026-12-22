"""
config/settings.py
------------------
Central configuration for the Automated Attendance System.
All tuneable constants live here so nothing is scattered across files.
"""

import os
import cv2

# ── Paths ────────────────────────────────────────────────────────────────────
BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

DATABASE_PATH   = os.path.join(BASE_DIR, "database", "attendance.db")
MODELS_DIR      = os.path.join(BASE_DIR, ".insightface", "models")
EXPORTS_DIR     = os.path.join(BASE_DIR, "exports")
ASSETS_DIR      = os.path.join(BASE_DIR, "assets")

# ── InsightFace / ArcFace ─────────────────────────────────────────────────────
INSIGHTFACE_ROOT    = BASE_DIR          # library looks for .insightface/ here
INSIGHTFACE_MODEL   = "buffalo_l"
FACE_DET_SIZE       = (320, 320)        # smaller = faster on CPU (was 640x640)
FACE_DET_THRESHOLD  = 0.5              # minimum detector confidence

# ── Recognition ───────────────────────────────────────────────────────────────
# Cosine similarity: 1.0 = identical, 0.0 = unrelated.
# buffalo_l ArcFace: same person typically scores 0.55–0.85
# different people typically score 0.10–0.40
# 0.50 is a safe threshold — strict enough to avoid false matches
RECOGNITION_THRESHOLD = 0.50           # below this → "Unknown"
ENROLLMENT_SAMPLE_COUNT = 10           # more samples = better accuracy

# ── Webcam ────────────────────────────────────────────────────────────────────
CAMERA_INDEX    = 0
CAMERA_BACKEND  = cv2.CAP_MSMF   # Media Foundation: most compatible on Windows
CAMERA_WIDTH    = 640
CAMERA_HEIGHT   = 480
CAMERA_FPS      = 30

# ── UI ────────────────────────────────────────────────────────────────────────
APP_TITLE   = "Automated Attendance System"
APP_WIDTH   = 1280
APP_HEIGHT  = 780
MIN_WIDTH   = 1024
MIN_HEIGHT  = 640

# CustomTkinter colour palette
COLOR_PRIMARY       = "#1a73e8"     # blue
COLOR_PRIMARY_HOVER = "#1557b0"
COLOR_SUCCESS       = "#34a853"
COLOR_WARNING       = "#fbbc04"
COLOR_DANGER        = "#ea4335"
COLOR_SIDEBAR_BG    = "#1e1e2e"
COLOR_SIDEBAR_TEXT  = "#cdd6f4"
COLOR_CONTENT_BG    = "#f8f9fa"
COLOR_CARD_BG       = "#ffffff"
COLOR_TEXT_PRIMARY  = "#202124"
COLOR_TEXT_SECONDARY= "#5f6368"
COLOR_BORDER        = "#e0e0e0"

FONT_FAMILY     = "Segoe UI"
FONT_SIZE_H1    = 24
FONT_SIZE_H2    = 18
FONT_SIZE_H3    = 14
FONT_SIZE_BODY  = 12
FONT_SIZE_SMALL = 10

# ── Security ──────────────────────────────────────────────────────────────────
BCRYPT_ROUNDS   = 12                # bcrypt work factor
SESSION_TIMEOUT = 3600              # seconds before auto-logout (not enforced in v1)

# Default admin credentials (changed on first login in production)
DEFAULT_ADMIN_USERNAME = "masho"
DEFAULT_ADMIN_PASSWORD = "Masho@123"

# ── Attendance ────────────────────────────────────────────────────────────────
# Minimum seconds between re-recording the same student in one session
ATTENDANCE_COOLDOWN = 30

# ── Reporting ─────────────────────────────────────────────────────────────────
REPORT_PAGE_SIZE = "A4"
