"""
ui/course_management_frame.py
-----------------------------
Admin page to create and manage courses.
Lecturers see it read-only (their own courses).
"""

import customtkinter as ctk
from tkinter import messagebox

from config.settings import (
    COLOR_PRIMARY, COLOR_DANGER, COLOR_CARD_BG,
    FONT_FAMILY, FONT_SIZE_H1, FONT_SIZE_H3, FONT_SIZE_BODY, FONT_SIZE_SMALL,
)
from services.course_service import CourseService
from services.user_service import UserService
from ui.components.data_table import DataTable
from database.models import User


class CourseManagementFrame(ctk.CTkFrame):

    def __init__(self, parent, current_user: User, **kwargs):
        super().__init__(parent, fg_color="transparent", **kwargs)
        self.current_user = current_user
        self.course_svc = CourseService()
        self.user_svc = UserService()
        self._selected_course_id = None
        self._lecturer_map = {}
        self._build()

    def on_enter(self):
        self._refresh_lecturers()
        self._load_courses()

    # ── Layout ─────────────────────────────────────────────────────────────

    def _build(self):
        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(2, weight=1)

        hdr = ctk.CTkFrame(self, fg_color="transparent")
        hdr.grid(row=0, column=0, sticky="ew", pady=(0, 12))
        ctk.CTkLabel(
            hdr, text="Course Management",
            font=(FONT_FAMILY, FONT_SIZE_H1, "bold"), text_color="#202124",
        ).pack(side="left")

        self._add_btn = ctk.CTkButton(
            hdr, text="+ Add Course", width=140, height=36,
            fg_color=COLOR_PRIMARY, hover_color="#1557b0",
            font=(FONT_FAMILY, FONT_SIZE_BODY, "bold"),
            command=self._open_add_dialog,
        )
        # Only admins can add courses
        if self.current_user.role == "admin":
            self._add_btn.pack(side="right")

        ctk.CTkButton(
            hdr, text="Refresh", width=90, height=36,
            fg_color=COLOR_CARD_BG, text_color="#202124",
            hover_color="#e8eaed", border_width=1, border_color="#e0e0e0",
            font=(FONT_FAMILY, FONT_SIZE_BODY),
            command=self._load_courses,
        ).pack(side="right", padx=(0, 8))

        # Course table
        self._table = DataTable(
            self,
            columns=["Course Code", "Course Name", "Department",
                     "Lecturer", "Status"],
            on_select=self._on_row_select,
        )
        self._table.grid(row=2, column=0, sticky="nsew")

        # Action row
        actions = ctk.CTkFrame(self, fg_color="transparent")
        actions.grid(row=3, column=0, sticky="ew", pady=(8, 0))

        self._del_btn = ctk.CTkButton(
            actions, text="🗑 Remove Course", width=140, height=34,
            state="disabled",
            fg_color=COLOR_CARD_BG, text_color=COLOR_DANGER,
            hover_color="#fce8e6", border_width=1, border_color=COLOR_DANGER,
            font=(FONT_FAMILY, FONT_SIZE_BODY),
            command=self._delete_course,
        )
        if self.current_user.role == "admin":
            self._del_btn.pack(side="left")

    # ── Data ───────────────────────────────────────────────────────────────

    def _refresh_lecturers(self):
        lecturers = [u for u in self.user_svc.list_users(active_only=True)
                     if u.role == "lecturer"]
        admins = [u for u in self.user_svc.list_users(active_only=True)
                  if u.role == "admin"]
        everyone = lecturers + admins
        self._lecturer_map = {f"{u.full_name} ({u.role})": u.id for u in everyone}

    def _load_courses(self):
        if self.current_user.role == "admin":
            courses = self.course_svc.list_courses()
        else:
            courses = self.course_svc.list_courses(
                lecturer_id=self.current_user.id
            )
        # Reverse lookup: lecturer id → display name
        id_to_name = {v: k for k, v in self._lecturer_map.items()}

        rows = []
        for c in courses:
            lecturer = id_to_name.get(c.lecturer_id, "—")
            rows.append((
                c.course_code,
                c.course_name,
                c.department or "—",
                lecturer,
                "Active" if c.is_active else "Inactive",
                c.id,
            ))
        self._table.set_rows(rows)
        self._selected_course_id = None
        self._del_btn.configure(state="disabled")

    def _on_row_select(self, iid, values):
        try:
            self._selected_course_id = int(iid)
            if self.current_user.role == "admin":
                self._del_btn.configure(state="normal")
        except (ValueError, TypeError):
            pass

    def _open_add_dialog(self):
        CourseDialog(self, lecturers=self._lecturer_map,
                     on_save=self._save_new)

    def _save_new(self, data: dict):
        try:
            self.course_svc.create_course(
                course_code=data["course_code"],
                course_name=data["course_name"],
                department=data.get("department"),
                lecturer_id=data.get("lecturer_id"),
            )
            self._load_courses()
            messagebox.showinfo("Success", "Course created.", parent=self)
        except ValueError as e:
            messagebox.showerror("Error", str(e), parent=self)

    def _delete_course(self):
        if self._selected_course_id is None:
            return
        if messagebox.askyesno(
            "Remove Course",
            "Remove this course?\n\nAttendance history is preserved, "
            "but no new sessions can be opened.",
            parent=self,
        ):
            self.course_svc.delete_course(self._selected_course_id)
            self._load_courses()


# ── Add Course Dialog ───────────────────────────────────────────────────────

class CourseDialog(ctk.CTkToplevel):
    def __init__(self, parent, lecturers: dict, on_save):
        super().__init__(parent)
        self.lecturers = lecturers
        self.on_save = on_save
        self.title("Add Course")
        self.geometry("440x460")
        self.resizable(False, False)
        self.grab_set()
        self._build()

    def _build(self):
        self.configure(fg_color="#f8f9fa")
        pad = {"padx": 32, "pady": 4}

        ctk.CTkLabel(self, text="Add New Course",
                     font=(FONT_FAMILY, FONT_SIZE_H3, "bold"),
                     ).pack(anchor="w", padx=32, pady=(24, 12))

        ctk.CTkLabel(self, text="Course Code (e.g. CVIP-401)", anchor="w",
                     font=(FONT_FAMILY, FONT_SIZE_SMALL)).pack(fill="x", **pad)
        self._code_var = ctk.StringVar()
        ctk.CTkEntry(self, textvariable=self._code_var, height=36,
                     corner_radius=8,
                     font=(FONT_FAMILY, FONT_SIZE_BODY)).pack(fill="x", **pad)

        ctk.CTkLabel(self, text="Course Name", anchor="w",
                     font=(FONT_FAMILY, FONT_SIZE_SMALL)).pack(fill="x", **pad)
        self._name_var = ctk.StringVar()
        ctk.CTkEntry(self, textvariable=self._name_var, height=36,
                     corner_radius=8,
                     font=(FONT_FAMILY, FONT_SIZE_BODY)).pack(fill="x", **pad)

        ctk.CTkLabel(self, text="Department (optional)", anchor="w",
                     font=(FONT_FAMILY, FONT_SIZE_SMALL)).pack(fill="x", **pad)
        self._dept_var = ctk.StringVar()
        ctk.CTkEntry(self, textvariable=self._dept_var, height=36,
                     corner_radius=8,
                     font=(FONT_FAMILY, FONT_SIZE_BODY)).pack(fill="x", **pad)

        ctk.CTkLabel(self, text="Lecturer", anchor="w",
                     font=(FONT_FAMILY, FONT_SIZE_SMALL)).pack(fill="x", **pad)
        self._lect_var = ctk.StringVar(
            value=next(iter(self.lecturers)) if self.lecturers else "—")
        ctk.CTkOptionMenu(
            self, variable=self._lect_var,
            values=list(self.lecturers.keys()) or ["—"],
            height=36, font=(FONT_FAMILY, FONT_SIZE_BODY),
        ).pack(fill="x", **pad)

        btn_row = ctk.CTkFrame(self, fg_color="transparent")
        btn_row.pack(fill="x", padx=32, pady=(16, 24))
        ctk.CTkButton(btn_row, text="Cancel", width=100, height=36,
                      fg_color="#f1f3f4", text_color="#202124",
                      hover_color="#e8eaed",
                      font=(FONT_FAMILY, FONT_SIZE_BODY),
                      command=self.destroy).pack(side="right", padx=(8, 0))
        ctk.CTkButton(btn_row, text="Create", width=100, height=36,
                      fg_color=COLOR_PRIMARY, hover_color="#1557b0",
                      font=(FONT_FAMILY, FONT_SIZE_BODY, "bold"),
                      command=self._submit).pack(side="right")

    def _submit(self):
        code = self._code_var.get().strip()
        name = self._name_var.get().strip()
        if not code or not name:
            messagebox.showerror("Error",
                                 "Course code and name are required.", parent=self)
            return
        lecturer_id = self.lecturers.get(self._lect_var.get())
        self.on_save({
            "course_code": code,
            "course_name": name,
            "department": self._dept_var.get().strip() or None,
            "lecturer_id": lecturer_id,
        })
        self.destroy()
