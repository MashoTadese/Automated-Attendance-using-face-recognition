"""
database/models.py
------------------
Pure-Python dataclasses that mirror every database table.

These are used as return types from service functions so the UI
never constructs raw dicts — it always gets typed objects.
"""

from dataclasses import dataclass, field
from datetime import datetime, date
from typing import Optional


@dataclass
class User:
    id: int
    username: str
    full_name: str
    role: str                      # 'admin' | 'lecturer'
    email: Optional[str]
    is_active: bool
    created_at: datetime
    # password_hash is intentionally excluded from the dataclass
    # so it is never accidentally returned to the UI layer


@dataclass
class Student:
    id: int
    student_id: str                # e.g. "HU/2021/0042"
    full_name: str
    department: str
    year: int
    section: Optional[str]
    email: Optional[str]
    phone: Optional[str]
    is_active: bool
    registered_by: Optional[int]   # FK → users.id
    created_at: datetime
    has_embedding: bool = False    # populated by join in service layer


@dataclass
class FaceEmbedding:
    id: int
    student_id: int                # FK → students.id
    embedding: bytes               # serialised numpy array (pickle)
    created_at: datetime


@dataclass
class Course:
    id: int
    course_code: str               # e.g. "CVIP-401"
    course_name: str
    department: Optional[str]
    lecturer_id: Optional[int]     # FK → users.id
    is_active: bool
    created_at: datetime


@dataclass
class AttendanceSession:
    id: int
    course_id: int                 # FK → courses.id
    lecturer_id: int               # FK → users.id
    session_date: date
    start_time: datetime
    end_time: Optional[datetime]
    status: str                    # 'open' | 'closed'
    notes: Optional[str]
    created_at: datetime
    # Computed fields populated by service layer
    course_name: str = ""
    course_code: str = ""
    lecturer_name: str = ""
    record_count: int = 0


@dataclass
class AttendanceRecord:
    id: int
    session_id: int                # FK → attendance_sessions.id
    student_id: int                # FK → students.id
    recognized_at: datetime
    confidence: float              # cosine similarity score 0–1
    method: str                    # 'face' | 'manual'
    # Computed fields populated by service layer
    student_name: str = ""
    student_code: str = ""
    department: str = ""
