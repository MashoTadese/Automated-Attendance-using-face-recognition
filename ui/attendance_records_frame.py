"""
ui/attendance_records_frame.py
------------------------------
Browse all sessions, view present/absent per session.
"""

import customtkinter as ctk
from tkinter import messagebox

from config.settings import (
    COLOR_PRIMARY, COLOR_SUCCESS, COLOR_DANGER, COLOR_CARD_BG,
    FONT_FAMILY, FONT_SIZE_H1, FONT_SIZE_H3, FONT_SIZE_BODY, FONT_SIZE_SMALL,
)
from services.attendance_service import AttendanceService
from services.course_service import CourseService
from ui.components.data_table import DataTable
from database.models import User


class AttendanceRecordsFrame(ctk.CTkFrame):

    def __init__(self, parent, current_user: User, **kwargs):
        super().__init__(parent, fg_color="transparent", **kwargs)
        self.current_user = current_user
        self.att_svc    = AttendanceService()
        self.course_svc = CourseService()
        self._selected_session_id = None
        self._build()

    def on_enter(self):
        self._load_sessions()

    # ── Layout ─────────────────────────────────────────────────────────────

    def _build(self):
        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(2, weight=1)

        hdr = ctk.CTkFrame(self, fg_color="transparent")
        hdr.grid(row=0, column=0, sticky="ew", pady=(0, 12))
        ctk.CTkLabel(
            hdr, text="Attendance Records",
            font=(FONT_FAMILY, FONT_SIZE_H1, "bold"), text_color="#202124",
        ).pack(side="left")

        # Filter bar
        filt = ctk.CTkFrame(self, fg_color="transparent")
        filt.grid(row=1, column=0, sticky="ew", pady=(0, 8))

        ctk.CTkLabel(filt, text="Status:", font=(FONT_FAMILY, FONT_SIZE_BODY)
                     ).pack(side="left", padx=(0, 4))
        self._status_var = ctk.StringVar(value="All")
        ctk.CTkOptionMenu(
            filt, variable=self._status_var,
            values=["All", "Open", "Closed"],
            width=110, height=34, font=(FONT_FAMILY, FONT_SIZE_BODY),
            command=lambda _: self._load_sessions(),
        ).pack(side="left", padx=(0, 16))

        ctk.CTkButton(
            filt, text="Refresh", width=90, height=34,
            fg_color=COLOR_CARD_BG, text_color="#202124",
            hover_color="#e8eaed", border_width=1, border_color="#e0e0e0",
            font=(FONT_FAMILY, FONT_SIZE_BODY),
            command=self._load_sessions,
        ).pack(side="left")

        # Session table
        self._session_table = DataTable(
            self,
            columns=["Date", "Course", "Lecturer",
                     "Start Time", "Status", "Present Count"],
            on_select=self._on_session_select,
        )
        self._session_table.grid(row=2, column=0, sticky="nsew", pady=(0, 8))

        # Detail panel
        detail = ctk.CTkFrame(self, fg_color=COLOR_CARD_BG, corner_radius=12)
        detail.grid(row=3, column=0, sticky="ew")
        detail.grid_columnconfigure(0, weight=1)
        detail.grid_columnconfigure(1, weight=1)

        ctk.CTkLabel(
            detail, text="Session Detail",
            font=(FONT_FAMILY, FONT_SIZE_H3, "bold"),
        ).grid(row=0, column=0, columnspan=2, sticky="w", padx=16, pady=(12, 4))

        # Present sub-table
        ctk.CTkLabel(detail, text="Present Students",
                     font=(FONT_FAMILY, FONT_SIZE_SMALL, "bold"),
                     text_color=COLOR_SUCCESS,
                     ).grid(row=1, column=0, sticky="w", padx=16)
        self._present_table = DataTable(
            detail,
            columns=["Student ID", "Name", "Department", "Time", "Conf %"],
            row_height=24,
        )
        self._present_table.grid(row=2, column=0, padx=16, pady=(4, 12), sticky="nsew")
        detail.grid_rowconfigure(2, weight=1)

        # Absent sub-table
        ctk.CTkLabel(detail, text="Absent Students",
                     font=(FONT_FAMILY, FONT_SIZE_SMALL, "bold"),
                     text_color=COLOR_DANGER,
                     ).grid(row=1, column=1, sticky="w", padx=16)
        self._absent_table = DataTable(
            detail,
            columns=["Student ID", "Name", "Department"],
            row_height=24,
        )
        self._absent_table.grid(row=2, column=1, padx=16, pady=(4, 12), sticky="nsew")

        # Manual close button for open sessions
        self._manual_close_btn = ctk.CTkButton(
            detail, text="🔒 Close Selected Session", height=34, state="disabled",
            fg_color=COLOR_DANGER, hover_color="#c5392e",
            font=(FONT_FAMILY, FONT_SIZE_BODY),
            command=self._manual_close,
        )
        self._manual_close_btn.grid(row=3, column=0, padx=16, pady=(0, 12), sticky="w")

        self.grid_rowconfigure(3, minsize=280)

    # ── Data ───────────────────────────────────────────────────────────────

    def _load_sessions(self):
        status_filter = self._status_var.get()
        status = None if status_filter == "All" else status_filter.lower()

        lecturer_id = (None if self.current_user.role == "admin"
                       else self.current_user.id)

        sessions = self.att_svc.list_sessions(status=status,
                                              lecturer_id=lecturer_id)
        rows = []
        for s in sessions:
            rows.append((
                s.session_date,
                f"{s.course_code} — {s.course_name}",
                s.lecturer_name,
                str(s.start_time)[:16],
                s.status.capitalize(),
                str(s.record_count),
                s.id,
            ))
        self._session_table.set_rows(rows)
        self._present_table.set_rows([])
        self._absent_table.set_rows([])

    def _on_session_select(self, iid, values):
        try:
            self._selected_session_id = int(iid)
        except (TypeError, ValueError):
            return

        # Load present students
        records = self.att_svc.get_session_records(self._selected_session_id)
        present_rows = [
            (r.student_code, r.student_name, r.department,
             str(r.recognized_at)[11:16],
             f"{r.confidence:.0%}",
             r.student_id)
            for r in records
        ]
        self._present_table.set_rows(present_rows)

        # Load absent students
        absent = self.att_svc.get_absent_students(self._selected_session_id)
        absent_rows = [
            (a["student_id"], a["full_name"], a["department"], a["id"])
            for a in absent
        ]
        self._absent_table.set_rows(absent_rows)

        # Enable close button if session is open
        session = self.att_svc.get_session(self._selected_session_id)
        if session and session.status == "open":
            self._manual_close_btn.configure(state="normal")
        else:
            self._manual_close_btn.configure(state="disabled")

    def _manual_close(self):
        if self._selected_session_id is None:
            return
        if messagebox.askyesno("Close Session",
                               "Close this session?", parent=self):
            self.att_svc.close_session(self._selected_session_id)
            self._load_sessions()
            messagebox.showinfo("Done", "Session closed.", parent=self)
