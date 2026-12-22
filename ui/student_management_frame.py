"""
ui/student_management_frame.py
------------------------------
Student management with inline Delete button on every row.
"""

import customtkinter as ctk
from tkinter import messagebox, ttk
import tkinter as tk

from config.settings import (
    COLOR_PRIMARY, COLOR_SUCCESS, COLOR_DANGER, COLOR_WARNING,
    COLOR_CARD_BG, COLOR_BORDER,
    FONT_FAMILY, FONT_SIZE_H1, FONT_SIZE_H3, FONT_SIZE_BODY, FONT_SIZE_SMALL,
)
from services.student_service import StudentService, ValidationError
from database.models import User, Student


class StudentManagementFrame(ctk.CTkFrame):

    def __init__(self, parent, current_user: User, **kwargs):
        super().__init__(parent, fg_color="transparent", **kwargs)
        self.current_user = current_user
        self.svc          = StudentService()
        self._build()

    def on_enter(self):
        self._load_students()

    # ── Layout ─────────────────────────────────────────────────────────────

    def _build(self):
        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(2, weight=1)

        # Header
        hdr = ctk.CTkFrame(self, fg_color="transparent")
        hdr.grid(row=0, column=0, sticky="ew", pady=(0, 12))
        ctk.CTkLabel(
            hdr, text="Student Management",
            font=(FONT_FAMILY, FONT_SIZE_H1, "bold"), text_color="#202124",
        ).pack(side="left")
        ctk.CTkButton(
            hdr, text="+ Add Student", width=140, height=38,
            fg_color=COLOR_PRIMARY, hover_color="#1557b0",
            font=(FONT_FAMILY, FONT_SIZE_BODY, "bold"),
            command=self._open_add_dialog,
        ).pack(side="right")
        ctk.CTkButton(
            hdr, text="🔄 Refresh", width=100, height=38,
            fg_color=COLOR_CARD_BG, text_color="#202124",
            hover_color="#e8eaed", border_width=1, border_color=COLOR_BORDER,
            font=(FONT_FAMILY, FONT_SIZE_BODY),
            command=self._load_students,
        ).pack(side="right", padx=(0, 8))

        # Search
        search_row = ctk.CTkFrame(self, fg_color="transparent")
        search_row.grid(row=1, column=0, sticky="ew", pady=(0, 8))
        self._search_var = ctk.StringVar()
        self._search_var.trace_add("write", lambda *_: self._load_students())
        ctk.CTkEntry(
            search_row, textvariable=self._search_var,
            placeholder_text="🔍  Search by name, ID, or department…",
            height=38, corner_radius=8,
            font=(FONT_FAMILY, FONT_SIZE_BODY),
        ).pack(fill="x")

        # Table with inline delete
        table_card = ctk.CTkFrame(
            self, fg_color=COLOR_CARD_BG, corner_radius=12,
        )
        table_card.grid(row=2, column=0, sticky="nsew")
        table_card.grid_rowconfigure(0, weight=1)
        table_card.grid_columnconfigure(0, weight=1)

        self._table_frame = table_card
        self._build_table(table_card)

        # Status bar
        self._status_label = ctk.CTkLabel(
            self, text="",
            font=(FONT_FAMILY, FONT_SIZE_SMALL), text_color="#5f6368",
        )
        self._status_label.grid(row=3, column=0, sticky="w", pady=(6, 0))

    def _build_table(self, parent):
        """Build the ttk Treeview with an extra Delete column."""
        style = ttk.Style()
        style.theme_use("clam")
        style.configure("Student.Treeview",
                        background="white", foreground="#202124",
                        rowheight=32, fieldbackground="white",
                        font=(FONT_FAMILY, FONT_SIZE_SMALL), borderwidth=0)
        style.configure("Student.Treeview.Heading",
                        background="#f1f3f4", foreground="#202124",
                        font=(FONT_FAMILY, FONT_SIZE_SMALL, "bold"), relief="flat")
        style.map("Student.Treeview",
                  background=[("selected", COLOR_PRIMARY)],
                  foreground=[("selected", "white")])

        columns = ("student_id", "full_name", "department",
                   "year", "section", "face_data", "status", "action")

        self._tree = ttk.Treeview(
            parent, columns=columns, show="headings",
            style="Student.Treeview", selectmode="browse",
        )

        # Column headings and widths
        col_config = [
            ("student_id",  "Student ID",   110),
            ("full_name",   "Full Name",    160),
            ("department",  "Department",   150),
            ("year",        "Year",          50),
            ("section",     "Section",       70),
            ("face_data",   "Face Data",     80),
            ("status",      "Status",        70),
            ("action",      "Action",        80),
        ]
        for col, heading, width in col_config:
            self._tree.heading(col, text=heading)
            self._tree.column(col, width=width, anchor="w", stretch=(col == "full_name"))

        # Scrollbars
        vsb = ttk.Scrollbar(parent, orient="vertical",
                            command=self._tree.yview)
        hsb = ttk.Scrollbar(parent, orient="horizontal",
                            command=self._tree.xview)
        self._tree.configure(yscrollcommand=vsb.set,
                             xscrollcommand=hsb.set)

        self._tree.grid(row=0, column=0, sticky="nsew", padx=(8, 0), pady=8)
        vsb.grid(row=0, column=1, sticky="ns", pady=8)
        hsb.grid(row=1, column=0, sticky="ew", padx=8)

        # Row colours
        self._tree.tag_configure("even", background="#f8f9fa")
        self._tree.tag_configure("odd",  background="white")

        # Click handler for the Action column
        self._tree.bind("<ButtonRelease-1>", self._on_tree_click)
        self._tree.bind("<Double-1>",        self._on_double_click)

    # ── Data ───────────────────────────────────────────────────────────────

    def _load_students(self, *_):
        # Clear existing rows
        for item in self._tree.get_children():
            self._tree.delete(item)

        search   = self._search_var.get().strip()
        students = self.svc.list_students(search=search, active_only=False)

        for i, s in enumerate(students):
            tag  = "even" if i % 2 == 0 else "odd"
            self._tree.insert(
                "", "end",
                iid=str(s.id),
                values=(
                    s.student_id,
                    s.full_name,
                    s.department,
                    s.year,
                    s.section or "—",
                    "✅ Yes" if s.has_embedding else "❌ No",
                    "Active" if s.is_active else "Inactive",
                    "🗑 Delete",          # always visible delete button
                ),
                tags=(tag,),
            )

        active = sum(1 for s in students if s.is_active)
        self._status_label.configure(
            text=f"{active} active  •  {len(students)} total students"
        )

    # ── Click handlers ──────────────────────────────────────────────────────

    def _on_tree_click(self, event):
        """Detect click on the Action column → delete that row's student."""
        region = self._tree.identify_region(event.x, event.y)
        if region != "cell":
            return
        col = self._tree.identify_column(event.x)
        # #8 is the 8th column = "action"
        if col != "#8":
            return
        iid = self._tree.identify_row(event.y)
        if not iid:
            return
        self._confirm_delete(int(iid))

    def _on_double_click(self, event):
        """Double-click any other column → open edit dialog."""
        region = self._tree.identify_region(event.x, event.y)
        col    = self._tree.identify_column(event.x)
        if region != "cell" or col == "#8":
            return
        iid = self._tree.identify_row(event.y)
        if not iid:
            return
        self._open_edit_dialog(int(iid))

    # ── Add / Edit ──────────────────────────────────────────────────────────

    def _open_add_dialog(self):
        StudentDialog(
            self, title="Add New Student",
            current_user=self.current_user,
            on_save=self._save_new,
        )

    def _open_edit_dialog(self, student_db_id: int):
        student = self.svc.get_student(student_db_id)
        if student:
            StudentDialog(
                self, title="Edit Student",
                current_user=self.current_user,
                student=student,
                on_save=lambda data: self._save_edit(student_db_id, data),
            )

    def _save_new(self, data: dict):
        try:
            self.svc.create_student(**data, registered_by=self.current_user.id)
            self._load_students()
            messagebox.showinfo("Success", "Student registered successfully.",
                                parent=self)
        except ValidationError as e:
            messagebox.showerror("Validation Error", str(e), parent=self)
        except Exception as e:
            messagebox.showerror("Error", str(e), parent=self)

    def _save_edit(self, student_db_id: int, data: dict):
        try:
            self.svc.update_student(student_db_id, **data)
            self._load_students()
            messagebox.showinfo("Success", "Student updated.", parent=self)
        except (ValidationError, ValueError) as e:
            messagebox.showerror("Error", str(e), parent=self)

    # ── Delete ──────────────────────────────────────────────────────────────

    def _confirm_delete(self, student_db_id: int):
        student = self.svc.get_student(student_db_id)
        if student is None:
            return

        confirm = messagebox.askyesno(
            "Delete Student",
            f"Permanently delete  {student.full_name}  ({student.student_id})?\n\n"
            f"⚠️  This will:\n"
            f"   • Remove the student record completely\n"
            f"   • Delete all stored facial data\n\n"
            f"Attendance history will be kept.\n"
            f"This cannot be undone.",
            parent=self,
        )
        if not confirm:
            return

        self.svc.delete_student(student_db_id, hard=True)
        self._load_students()
        messagebox.showinfo(
            "Deleted",
            f"{student.full_name} has been permanently deleted.",
            parent=self,
        )


# ── Student Dialog ──────────────────────────────────────────────────────────

class StudentDialog(ctk.CTkToplevel):

    DEPARTMENTS = [
        "Computer Science", "Information Technology",
        "Software Engineering", "Electrical Engineering",
        "Civil Engineering", "Mechanical Engineering",
        "Natural Science", "Social Science", "Other",
    ]

    def __init__(self, parent, title: str, current_user: User,
                 student: Student = None, on_save=None):
        super().__init__(parent)
        self.on_save = on_save
        self.student = student
        self.title(title)
        self.geometry("500x620")
        self.minsize(500, 580)
        self.resizable(True, True)
        self.grab_set()
        self.after(50, self.lift)
        self._build()
        if student:
            self._populate(student)

    def _build(self):
        self.configure(fg_color="#f8f9fa")
        self.grid_rowconfigure(1, weight=1)
        self.grid_columnconfigure(0, weight=1)

        ctk.CTkLabel(
            self, text=self.title(),
            font=(FONT_FAMILY, FONT_SIZE_H3, "bold"), text_color="#202124",
        ).grid(row=0, column=0, sticky="w", padx=32, pady=(24, 8))

        scroll = ctk.CTkScrollableFrame(self, fg_color="transparent")
        scroll.grid(row=1, column=0, sticky="nsew", padx=16)
        scroll.grid_columnconfigure(0, weight=1)

        pad = {"padx": 16, "pady": 4}
        self._vars = {}

        for label, key in [
            ("Student ID",         "student_id"),
            ("Full Name",          "full_name"),
            ("Email (optional)",   "email"),
            ("Phone (optional)",   "phone"),
            ("Section (optional)", "section"),
        ]:
            ctk.CTkLabel(scroll, text=label, anchor="w",
                         font=(FONT_FAMILY, FONT_SIZE_SMALL)
                         ).pack(fill="x", **pad)
            var = ctk.StringVar()
            ctk.CTkEntry(
                scroll, textvariable=var, height=38, corner_radius=8,
                state="disabled" if (self.student and key == "student_id")
                       else "normal",
                font=(FONT_FAMILY, FONT_SIZE_BODY),
            ).pack(fill="x", **pad)
            self._vars[key] = var

        ctk.CTkLabel(scroll, text="Department", anchor="w",
                     font=(FONT_FAMILY, FONT_SIZE_SMALL)
                     ).pack(fill="x", **pad)
        self._dept_var = ctk.StringVar(value=self.DEPARTMENTS[0])
        ctk.CTkOptionMenu(
            scroll, variable=self._dept_var, values=self.DEPARTMENTS,
            height=38, font=(FONT_FAMILY, FONT_SIZE_BODY),
        ).pack(fill="x", **pad)

        ctk.CTkLabel(scroll, text="Year", anchor="w",
                     font=(FONT_FAMILY, FONT_SIZE_SMALL)
                     ).pack(fill="x", **pad)
        self._year_var = ctk.StringVar(value="1")
        ctk.CTkOptionMenu(
            scroll, variable=self._year_var,
            values=["1", "2", "3", "4", "5", "6", "7", "8"],
            height=38, font=(FONT_FAMILY, FONT_SIZE_BODY),
        ).pack(fill="x", **pad)

        # Bottom buttons
        btn_row = ctk.CTkFrame(self, fg_color="white",
                               border_width=1, border_color=COLOR_BORDER,
                               corner_radius=0)
        btn_row.grid(row=2, column=0, sticky="ew")

        ctk.CTkButton(
            btn_row, text="Cancel", width=110, height=42,
            fg_color="#f1f3f4", text_color="#202124", hover_color="#e8eaed",
            font=(FONT_FAMILY, FONT_SIZE_BODY),
            command=self.destroy,
        ).pack(side="right", padx=16, pady=12)

        ctk.CTkButton(
            btn_row, text="💾  Save Student", width=160, height=42,
            fg_color=COLOR_PRIMARY, hover_color="#1557b0",
            font=(FONT_FAMILY, FONT_SIZE_BODY, "bold"),
            command=self._submit,
        ).pack(side="right", padx=(0, 8), pady=12)

    def _populate(self, s: Student):
        self._vars["student_id"].set(s.student_id)
        self._vars["full_name"].set(s.full_name)
        self._vars["email"].set(s.email or "")
        self._vars["phone"].set(s.phone or "")
        self._vars["section"].set(s.section or "")
        if s.department in self.DEPARTMENTS:
            self._dept_var.set(s.department)
        self._year_var.set(str(s.year))

    def _submit(self):
        data = {k: v.get().strip() or None for k, v in self._vars.items()}
        if not data.get("student_id"):
            messagebox.showerror("Error", "Student ID is required.", parent=self)
            return
        if not data.get("full_name"):
            messagebox.showerror("Error", "Full name is required.", parent=self)
            return
        data["department"] = self._dept_var.get()
        data["year"]       = int(self._year_var.get())
        if self.on_save:
            self.on_save(data)
        self.destroy()
