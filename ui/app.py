"""
ui/app.py
---------
Main application window. Hosts the sidebar and swaps content frames
when the user navigates. Owns the current_user session object.
"""

import customtkinter as ctk
from tkinter import messagebox
from typing import Optional

from config.settings import APP_TITLE, APP_WIDTH, APP_HEIGHT, MIN_WIDTH, MIN_HEIGHT
from database.models import User
from ui.components.sidebar import Sidebar


class MainApp(ctk.CTk):
    """
    Container window. The sidebar lives on the left; a content frame
    fills the rest. Each page is created lazily on first visit.
    """

    def __init__(self, current_user: User, on_logout):
        super().__init__()
        self.current_user = current_user
        self.on_logout_cb = on_logout
        self._frames: dict = {}
        self._current_key: Optional[str] = None

        ctk.set_appearance_mode("light")
        ctk.set_default_color_theme("blue")

        self.title(f"{APP_TITLE} — {current_user.full_name} ({current_user.role})")
        self.geometry(f"{APP_WIDTH}x{APP_HEIGHT}")
        self.minsize(MIN_WIDTH, MIN_HEIGHT)

        self._build_layout()
        self._sidebar.set_active("dashboard")

    # ── Layout ─────────────────────────────────────────────────────────────

    def _build_layout(self):
        self.grid_columnconfigure(1, weight=1)
        self.grid_rowconfigure(0, weight=1)

        self._sidebar = Sidebar(
            self,
            current_user=self.current_user,
            on_navigate=self._navigate,
            on_logout=self._logout,
        )
        self._sidebar.grid(row=0, column=0, sticky="nsew")

        self._content = ctk.CTkFrame(self, fg_color="#f0f2f5", corner_radius=0)
        self._content.grid(row=0, column=1, sticky="nsew")
        self._content.grid_rowconfigure(0, weight=1)
        self._content.grid_columnconfigure(0, weight=1)

    # ── Navigation ─────────────────────────────────────────────────────────

    def _navigate(self, key: str):
        if key == self._current_key:
            return
        # Stop any active cameras in the previous frame
        if self._current_key and self._current_key in self._frames:
            prev = self._frames[self._current_key]
            if hasattr(prev, "on_leave"):
                prev.on_leave()
            prev.grid_remove()

        frame = self._get_or_create_frame(key)
        frame.grid(row=0, column=0, sticky="nsew", padx=16, pady=16)
        self._current_key = key
        if hasattr(frame, "on_enter"):
            frame.on_enter()

    def _get_or_create_frame(self, key: str):
        if key not in self._frames:
            self._frames[key] = self._create_frame(key)
        return self._frames[key]

    def _create_frame(self, key: str):
        """Lazy-import each frame module to keep startup time fast."""
        parent = self._content
        u = self.current_user

        if key == "dashboard":
            from ui.dashboard_frame import DashboardFrame
            return DashboardFrame(parent, current_user=u)
        elif key == "courses":
            from ui.course_management_frame import CourseManagementFrame
            return CourseManagementFrame(parent, current_user=u)
        elif key == "students":
            from ui.student_management_frame import StudentManagementFrame
            return StudentManagementFrame(parent, current_user=u)
        elif key == "face_recognition":
            from ui.face_recognition_frame import FaceRecognitionFrame
            return FaceRecognitionFrame(parent, current_user=u)
        elif key == "face_registration":
            from ui.face_registration_frame import FaceRegistrationFrame
            return FaceRegistrationFrame(parent, current_user=u)
        elif key == "take_attendance":
            from ui.take_attendance_frame import TakeAttendanceFrame
            return TakeAttendanceFrame(parent, current_user=u)
        elif key == "attendance_records":
            from ui.attendance_records_frame import AttendanceRecordsFrame
            return AttendanceRecordsFrame(parent, current_user=u)
        elif key == "evaluation":
            from ui.evaluation_frame import EvaluationFrame
            return EvaluationFrame(parent, current_user=u)
        elif key == "reports":
            from ui.reports_frame import ReportsFrame
            return ReportsFrame(parent, current_user=u)
        elif key == "user_management":
            from ui.user_management_frame import UserManagementFrame
            return UserManagementFrame(parent, current_user=u)
        elif key == "settings":
            from ui.settings_frame import SettingsFrame
            return SettingsFrame(parent, current_user=u)
        else:
            return ctk.CTkLabel(parent, text=f"Page '{key}' not found")

    # ── Logout ─────────────────────────────────────────────────────────────

    def _logout(self):
        if messagebox.askyesno("Logout", "Are you sure you want to log out?"):
            # Stop any running cameras
            for f in self._frames.values():
                if hasattr(f, "on_leave"):
                    f.on_leave()
            self.on_logout_cb()
