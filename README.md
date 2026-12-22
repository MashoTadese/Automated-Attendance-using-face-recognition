# Automated Attendance System Using Face Recognition

**Haramaya University — Computer Vision and Image Processing Group Project**

---

## Overview

This desktop application automates student attendance using real-time face recognition via a connected webcam. Recognized students are automatically marked present in the database. Lecturers and administrators can view attendance records and generate detailed reports.

**Technology:** Python 3.13 · OpenCV 5 · InsightFace/ArcFace · SQLite · CustomTkinter

---

## Prerequisites

- Windows 10/11
- Python 3.9 or later (tested on 3.13.13)
- A USB or built-in webcam
- ~700 MB free disk space (for the face recognition models)

---

## Installation

```bash
# 1. Navigate to the project folder
cd "automated-attendance-system"

# 2. Install all dependencies
pip install -r requirements.txt

# 3. Run the application
python main.py
```

The database is created automatically on first run.

---

## Default Login

| Field    | Value        |
|----------|-------------|
| Username | `admin`      |
| Password | `Admin@123`  |

**Change this password immediately after first login (Settings → Change Password).**

---

## Project Structure

```
automated-attendance-system/
├── main.py                        # Entry point
├── requirements.txt
├── README.md
│
├── config/
│   └── settings.py                # All constants and thresholds
│
├── database/
│   ├── connection.py              # SQLite connection manager
│   ├── migrations.py              # Schema creation + admin seed
│   └── models.py                  # Dataclass models
│
├── services/
│   ├── auth_service.py            # Login, password hashing
│   ├── student_service.py         # Student CRUD
│   ├── course_service.py          # Course CRUD
│   ├── attendance_service.py      # Session & record management
│   ├── user_service.py            # User account management
│   └── report_service.py          # Pandas-based report aggregation
│
├── face_recognition_module/
│   ├── detector.py                # Face detection wrapper
│   ├── encoder.py                 # Embedding generation & storage
│   ├── recognizer.py             # Gallery matching (cosine similarity)
│   └── pipeline.py               # End-to-end detection → recognition
│
├── ui/
│   ├── app.py                     # Main window & navigation
│   ├── login_window.py
│   ├── dashboard_frame.py
│   ├── student_management_frame.py
│   ├── face_registration_frame.py
│   ├── take_attendance_frame.py
│   ├── attendance_records_frame.py
│   ├── reports_frame.py
│   ├── user_management_frame.py
│   ├── settings_frame.py
│   └── components/
│       ├── sidebar.py
│       ├── data_table.py
│       └── camera_widget.py
│
├── reports/
│   └── pdf_generator.py
│
├── .insightface/models/buffalo_l/ # ArcFace + detector models (pre-downloaded)
├── exports/                       # Generated CSV and PDF reports
└── database/
    └── attendance.db              # SQLite database (auto-created)
```

---

## Workflow

### 1. Register Students
1. Log in as Admin
2. Go to **Student Management** → Add Student
3. Enter student ID, name, department, year, section
4. Go to **Face Registration**, select the student, click Start Camera
5. The system automatically captures 5 facial samples

### 2. Create a Course (Admin)
- Courses must be created by an Admin before sessions can be opened
- Assign a lecturer to each course

### 3. Take Attendance (Lecturer)
1. Go to **Take Attendance**
2. Select a course from the dropdown
3. Click **Open Session**
4. Click **Start Camera**
5. Recognized students appear in the "Present" list automatically
6. Click **Close Session** when done

### 4. View Records
- **Attendance Records** shows all sessions with present/absent breakdowns

### 5. Generate Reports
- **Reports** supports: Daily, Weekly, Monthly, By Student, By Course, Attendance %
- Export to CSV or PDF

---

## How Face Recognition Works (Defense Explanation)

1. **Detection**: The SCRFD neural network scans each video frame and returns bounding boxes around any human faces.

2. **Alignment**: 5 facial landmarks (eye corners, nose tip, mouth corners) are detected. The face is geometrically rotated so the eyes are always horizontal — this removes pose variation.

3. **Embedding**: The aligned face is passed through the ArcFace deep neural network (ResNet-50 backbone, trained on 600,000 identities). It outputs a 512-dimensional vector — a "numerical fingerprint" of the face.

4. **Matching**: The live embedding is compared to every stored embedding using **cosine similarity** (essentially the angle between two 512-d vectors). A score of 1.0 means identical; 0.0 means completely different. If the best score exceeds the threshold (default: 0.40), the face is identified.

5. **Recording**: A matched identity is recorded exactly once per session — the UNIQUE constraint in the database enforces this even if the same face is detected many times.

---

## Recognition Threshold

Configured in `config/settings.py`:

```python
RECOGNITION_THRESHOLD = 0.40
```

- **Lower** → stricter (fewer false acceptances, more false rejections)
- **Higher** → looser (more acceptances, risk of false matches)

For classroom use with good lighting, 0.40 is a reasonable starting point.

---

## Privacy Notice

This system processes biometric (facial) data. It is intended for use with **informed consent from all participants**. All facial data is stored locally on this machine. Students can have their biometric data removed at any time via Student Management → Remove.

Do not deploy on real students without institutional approval from Haramaya University's research ethics committee.

---

## Known Limitations

1. **Single webcam only** — no multi-camera support in v1
2. **Lighting sensitivity** — recognition degrades under very dim or uneven lighting
3. **Head pose** — accuracy drops above ±30° from frontal view
4. **No liveness detection** — a printed photograph may fool the system (future work)
5. **CPU-only inference** — processing is slower than GPU-accelerated deployment
6. **~0.5–2 FPS** recognition throughput on typical laptop CPUs (ArcFace is compute-heavy)

---

## Running Tests

```bash
cd automated-attendance-system
python -m pytest tests/ -v
```

---

## Group Members

| Name | ID | Role |
|------|----|------|
| (Member 1) | | |
| (Member 2) | | |
| (Member 3) | | |
| (Member 4) | | |

---

*Haramaya University, Ethiopia — Computer Vision and Image Processing, 2024/2025*
