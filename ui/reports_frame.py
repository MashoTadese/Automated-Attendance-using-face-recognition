"""
ui/reports_frame.py
-------------------
Attendance reports with working table display, charts and export.

Report types:
  - Daily      — all attendance for a specific date
  - Weekly     — all attendance for a week
  - Monthly    — all attendance for a month
  - By Student — full history for one student
  - By Course  — full history for one course
  - Attendance % — per-student attendance rate for a course
"""

import os
from datetime import date, timedelta
import customtkinter as ctk
from tkinter import messagebox, ttk
import tkinter as tk
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg

from config.settings import (
    COLOR_PRIMARY, COLOR_SUCCESS, COLOR_CARD_BG, COLOR_BORDER,
    FONT_FAMILY, FONT_SIZE_H1, FONT_SIZE_H3, FONT_SIZE_BODY, FONT_SIZE_SMALL,
    EXPORTS_DIR,
)
from services.report_service import ReportService
from services.student_service import StudentService
from services.course_service import CourseService
from reports.pdf_generator import export_pdf, export_csv
from database.models import User


class ReportsFrame(ctk.CTkFrame):

    def __init__(self, parent, current_user: User, **kwargs):
        super().__init__(parent, fg_color="transparent", **kwargs)
        self.current_user = current_user
        self.report_svc   = ReportService()
        self.student_svc  = StudentService()
        self.course_svc   = CourseService()
        self._current_df  = None
        self._chart_canvas = None
        self._student_map  = {}
        self._course_map   = {}
        self._build()

    def on_enter(self):
        self._refresh_dropdowns()
        # Auto-generate daily report immediately when page opens
        self._generate()

    # ── Layout ─────────────────────────────────────────────────────────────

    def _build(self):
        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(2, weight=1)

        # ── Header ──────────────────────────────────────────────────────
        hdr = ctk.CTkFrame(self, fg_color="transparent")
        hdr.grid(row=0, column=0, sticky="ew", pady=(0, 12))
        ctk.CTkLabel(
            hdr, text="Reports",
            font=(FONT_FAMILY, FONT_SIZE_H1, "bold"), text_color="#202124",
        ).pack(side="left")

        # ── Controls bar ─────────────────────────────────────────────────
        ctrl = ctk.CTkFrame(self, fg_color=COLOR_CARD_BG, corner_radius=12)
        ctrl.grid(row=1, column=0, sticky="ew", pady=(0, 10))

        # Row 1: report type + date + generate + export
        row1 = ctk.CTkFrame(ctrl, fg_color="transparent")
        row1.pack(fill="x", padx=16, pady=(12, 4))

        ctk.CTkLabel(row1, text="Report Type:",
                     font=(FONT_FAMILY, FONT_SIZE_BODY)
                     ).pack(side="left", padx=(0, 6))

        self._type_var = ctk.StringVar(value="Daily")
        ctk.CTkOptionMenu(
            row1, variable=self._type_var,
            values=["Daily", "Weekly", "Monthly",
                    "By Student", "By Course", "Attendance %"],
            width=145, height=36,
            font=(FONT_FAMILY, FONT_SIZE_BODY),
            command=self._on_type_change,
        ).pack(side="left", padx=(0, 16))
        ctk.CTkLabel(row1, text="Date (YYYY-MM-DD):",
                     font=(FONT_FAMILY, FONT_SIZE_BODY)
                     ).pack(side="left", padx=(0, 6))
        self._date_var = ctk.StringVar(
            value=date.today().isoformat()
        )
        ctk.CTkEntry(
            row1, textvariable=self._date_var,
            width=120, height=36,
            font=(FONT_FAMILY, FONT_SIZE_BODY),
        ).pack(side="left", padx=(0, 16))

        ctk.CTkButton(
            row1, text="📊  Generate", width=120, height=36,
            fg_color=COLOR_PRIMARY, hover_color="#1557b0",
            font=(FONT_FAMILY, FONT_SIZE_BODY, "bold"),
            command=self._generate,
        ).pack(side="left", padx=(0, 8))

        ctk.CTkButton(
            row1, text="⬇ CSV", width=90, height=36,
            fg_color="#f1f3f4", text_color="#202124",
            hover_color="#e8eaed", border_width=1, border_color=COLOR_BORDER,
            font=(FONT_FAMILY, FONT_SIZE_BODY),
            command=self._export_csv,
        ).pack(side="left", padx=(0, 4))

        ctk.CTkButton(
            row1, text="⬇ PDF", width=90, height=36,
            fg_color="#f1f3f4", text_color="#202124",
            hover_color="#e8eaed", border_width=1, border_color=COLOR_BORDER,
            font=(FONT_FAMILY, FONT_SIZE_BODY),
            command=self._export_pdf,
        ).pack(side="left")

        # Row 2: student / course selector (shown when needed)
        self._row2 = ctk.CTkFrame(ctrl, fg_color="transparent")
        self._row2.pack(fill="x", padx=16, pady=(0, 12))

        self._sel_label = ctk.CTkLabel(
            self._row2, text="Select Student:",
            font=(FONT_FAMILY, FONT_SIZE_BODY),
        )
        self._student_var = ctk.StringVar()
        self._student_menu = ctk.CTkOptionMenu(
            self._row2, variable=self._student_var,
            values=["(no students)"],
            width=260, height=36,
            font=(FONT_FAMILY, FONT_SIZE_BODY),
        )

        self._course_label = ctk.CTkLabel(
            self._row2, text="Select Course:",
            font=(FONT_FAMILY, FONT_SIZE_BODY),
        )
        self._course_var = ctk.StringVar()
        self._course_menu = ctk.CTkOptionMenu(
            self._row2, variable=self._course_var,
            values=["(no courses)"],
            width=300, height=36,
            font=(FONT_FAMILY, FONT_SIZE_BODY),
        )

        # Status bar
        self._status_label = ctk.CTkLabel(
            ctrl, text="Select a report type and click Generate.",
            font=(FONT_FAMILY, FONT_SIZE_SMALL), text_color="#5f6368",
        )
        self._status_label.pack(anchor="w", padx=16, pady=(0, 8))

        # ── Results: table (left) + chart (right) ────────────────────────
        result = ctk.CTkFrame(self, fg_color="transparent")
        result.grid(row=2, column=0, sticky="nsew")
        result.grid_columnconfigure(0, weight=3)
        result.grid_columnconfigure(1, weight=2)
        result.grid_rowconfigure(0, weight=1)

        # Table
        table_card = ctk.CTkFrame(
            result, fg_color=COLOR_CARD_BG, corner_radius=12,
        )
        table_card.grid(row=0, column=0, padx=(0, 8), sticky="nsew")
        table_card.grid_rowconfigure(0, weight=1)
        table_card.grid_columnconfigure(0, weight=1)
        self._table_card = table_card
        self._build_table(table_card)

        # Chart
        self._chart_card = ctk.CTkFrame(
            result, fg_color=COLOR_CARD_BG, corner_radius=12,
        )
        self._chart_card.grid(row=0, column=1, padx=(8, 0), sticky="nsew")
        self._chart_card.grid_rowconfigure(1, weight=1)
        self._chart_card.grid_columnconfigure(0, weight=1)

        ctk.CTkLabel(
            self._chart_card, text="Chart",
            font=(FONT_FAMILY, FONT_SIZE_H3, "bold"),
        ).grid(row=0, column=0, sticky="w", padx=16, pady=(12, 4))

        self._chart_area = ctk.CTkFrame(
            self._chart_card, fg_color="transparent",
        )
        self._chart_area.grid(row=1, column=0, sticky="nsew", padx=8, pady=(0, 8))
        self._chart_area.grid_rowconfigure(0, weight=1)
        self._chart_area.grid_columnconfigure(0, weight=1)

        self._chart_placeholder = ctk.CTkLabel(
            self._chart_area,
            text="Chart appears after\nyou generate a report.",
            font=(FONT_FAMILY, FONT_SIZE_BODY), text_color="#9aa0a6",
        )
        self._chart_placeholder.grid(row=0, column=0)

    # ── Table ──────────────────────────────────────────────────────────────

    def _build_table(self, parent):
        style = ttk.Style()
        style.theme_use("clam")
        style.configure("Report.Treeview",
                        background="white", foreground="#202124",
                        rowheight=28, fieldbackground="white",
                        font=(FONT_FAMILY, FONT_SIZE_SMALL), borderwidth=0)
        style.configure("Report.Treeview.Heading",
                        background="#f1f3f4", foreground="#202124",
                        font=(FONT_FAMILY, FONT_SIZE_SMALL, "bold"),
                        relief="flat")
        style.map("Report.Treeview",
                  background=[("selected", COLOR_PRIMARY)],
                  foreground=[("selected", "white")])

        self._tree = ttk.Treeview(
            parent, show="headings",
            style="Report.Treeview",
        )
        vsb = ttk.Scrollbar(parent, orient="vertical",
                            command=self._tree.yview)
        hsb = ttk.Scrollbar(parent, orient="horizontal",
                            command=self._tree.xview)
        self._tree.configure(yscrollcommand=vsb.set,
                             xscrollcommand=hsb.set)

        self._tree.grid(row=0, column=0, sticky="nsew", padx=(8, 0), pady=8)
        vsb.grid(row=0, column=1, sticky="ns", pady=8)
        hsb.grid(row=1, column=0, sticky="ew", padx=8)

        self._tree.tag_configure("even", background="#f8f9fa")
        self._tree.tag_configure("odd",  background="white")

    def _populate_table(self, df):
        """Clear and refill the table with new dataframe data."""
        # Reset columns
        self._tree["columns"] = list(df.columns)
        self._tree["show"]    = "headings"

        for col in df.columns:
            w = 160 if any(x in col for x in ["Name","Course","Dept"]) else 100
            self._tree.heading(col, text=col)
            self._tree.column(col, width=w, anchor="w", stretch=True)

        # Clear rows
        for item in self._tree.get_children():
            self._tree.delete(item)

        if df.empty:
            return

        # Insert rows
        for i, (_, row) in enumerate(df.iterrows()):
            tag = "even" if i % 2 == 0 else "odd"
            self._tree.insert(
                "", "end",
                values=list(row.astype(str)),
                tags=(tag,),
            )

    # ── Dropdowns ──────────────────────────────────────────────────────────

    def _refresh_dropdowns(self):
        students = self.student_svc.list_students()
        self._student_map = {
            f"{s.student_id} — {s.full_name}": s.id for s in students
        }
        vals = list(self._student_map.keys()) or ["(no students)"]
        self._student_menu.configure(values=vals)
        if self._student_map:
            self._student_var.set(vals[0])

        courses = self.course_svc.list_courses()
        self._course_map = {
            f"{c.course_code} — {c.course_name}": c.id for c in courses
        }
        vals2 = list(self._course_map.keys()) or ["(no courses)"]
        self._course_menu.configure(values=vals2)
        if self._course_map:
            self._course_var.set(vals2[0])

    def _on_type_change(self, t: str):
        # Hide both selectors first
        self._sel_label.pack_forget()
        self._student_menu.pack_forget()
        self._course_label.pack_forget()
        self._course_menu.pack_forget()

        if t == "By Student":
            self._sel_label.pack(side="left", padx=(0, 8))
            self._student_menu.pack(side="left")
        elif t in ("By Course", "Attendance %"):
            self._course_label.pack(side="left", padx=(0, 8))
            self._course_menu.pack(side="left")

        # Auto-generate immediately when type changes
        self._generate()

    # ── Generate ───────────────────────────────────────────────────────────

    def _generate(self):
        t = self._type_var.get()
        try:
            df, title = self._get_report(t)
        except Exception as e:
            messagebox.showerror("Error", str(e), parent=self)
            return

        self._current_df = df
        self._populate_table(df)
        self._draw_chart(df, t, title)

        count = len(df)
        if count == 0:
            self._status_label.configure(
                text=f"{title} — No records found.",
                text_color="#ea4335",
            )
        else:
            self._status_label.configure(
                text=f"{title} — {count} record(s) found.",
                text_color=COLOR_SUCCESS,
            )

    def _get_report(self, t: str):
        d_str = self._date_var.get().strip()
        today = date.today()

        if t == "Daily":
            # Use typed date or default to today
            try:
                d = date.fromisoformat(d_str) if d_str else today
            except ValueError:
                d = today
            df    = self.report_svc.daily_report(d)
            title = f"Daily — {d.strftime('%d %b %Y')}"

        elif t == "Weekly":
            try:
                d = date.fromisoformat(d_str) if d_str else today
            except ValueError:
                d = today
            monday = d - timedelta(days=d.weekday())
            df     = self.report_svc.weekly_report(monday)
            sunday = monday + timedelta(days=6)
            title  = (f"Weekly — {monday.strftime('%d %b')} "
                      f"to {sunday.strftime('%d %b %Y')}")

        elif t == "Monthly":
            try:
                parts = d_str.split("-") if d_str else []
                y = int(parts[0]) if len(parts) >= 1 else today.year
                m = int(parts[1]) if len(parts) >= 2 else today.month
            except (ValueError, IndexError):
                y, m = today.year, today.month
            df    = self.report_svc.monthly_report(y, m)
            title = f"Monthly — {date(y, m, 1).strftime('%B %Y')}"

        elif t == "By Student":
            sel = self._student_var.get()
            sid = self._student_map.get(sel)
            if not sid:
                # Auto-pick first student if available
                if self._student_map:
                    sid = next(iter(self._student_map.values()))
                    sel = next(iter(self._student_map.keys()))
                else:
                    raise ValueError(
                        "No students registered yet.\n"
                        "Add students first from Student Management."
                    )
            df    = self.report_svc.student_report(sid)
            title = f"Student History — {sel}"

        elif t == "By Course":
            sel = self._course_var.get()
            cid = self._course_map.get(sel)
            if not cid:
                if self._course_map:
                    cid = next(iter(self._course_map.values()))
                    sel = next(iter(self._course_map.keys()))
                else:
                    raise ValueError(
                        "No courses available.\n"
                        "Create a course first from Course Management."
                    )
            df    = self.report_svc.course_report(cid)
            title = f"Course Report — {sel}"

        else:  # Attendance %
            sel = self._course_var.get()
            cid = self._course_map.get(sel)
            if not cid:
                if self._course_map:
                    cid = next(iter(self._course_map.values()))
                    sel = next(iter(self._course_map.keys()))
                else:
                    raise ValueError(
                        "No courses available.\n"
                        "Create a course first from Course Management."
                    )
            df    = self.report_svc.attendance_percentage(cid)
            title = f"Attendance % — {sel}"

        return df, title

    # ── Chart ──────────────────────────────────────────────────────────────

    def _draw_chart(self, df, report_type: str, title: str):
        # Remove old chart
        if self._chart_canvas:
            self._chart_canvas.get_tk_widget().destroy()
            self._chart_canvas = None
        self._chart_placeholder.grid_remove()

        fig, ax = plt.subplots(figsize=(4.2, 3.2), dpi=90)
        fig.patch.set_facecolor("white")
        ax.set_facecolor("white")
        ax.spines["top"].set_visible(False)
        ax.spines["right"].set_visible(False)

        plotted = False

        if df.empty:
            ax.text(0.5, 0.5, "No data to display",
                    ha="center", va="center", fontsize=11,
                    color="#9aa0a6", transform=ax.transAxes)
            plotted = True

        elif report_type in ("Daily", "Weekly", "Monthly", "By Student", "By Course"):
            if "Date" in df.columns:
                counts = df.groupby("Date").size().reset_index(name="Count")
                ax.bar(counts["Date"], counts["Count"],
                       color=COLOR_PRIMARY, alpha=0.85, width=0.6)
                ax.set_ylabel("Students Present", fontsize=8)
                ax.tick_params(axis="x", rotation=35, labelsize=7)
                ax.set_title("Attendance per Day", fontsize=9, pad=4)
                plotted = True

        elif report_type == "Attendance %":
            if "Attendance %" in df.columns and "Student Name" in df.columns:
                top = df.nlargest(10, "Attendance %")
                bars = ax.barh(top["Student Name"], top["Attendance %"],
                               color=COLOR_PRIMARY, alpha=0.85)
                ax.set_xlabel("Attendance %", fontsize=8)
                ax.set_xlim(0, 110)
                ax.tick_params(labelsize=7)
                ax.set_title("Top 10 by Attendance %", fontsize=9, pad=4)
                # Add value labels
                for bar, val in zip(bars, top["Attendance %"]):
                    ax.text(bar.get_width() + 1, bar.get_y() + bar.get_height()/2,
                            f"{val}%", va="center", fontsize=7)
                plotted = True

        if not plotted:
            ax.text(0.5, 0.5, "No chart available\nfor this report",
                    ha="center", va="center", fontsize=10,
                    color="#9aa0a6", transform=ax.transAxes)

        fig.tight_layout(pad=1.5)
        canvas = FigureCanvasTkAgg(fig, master=self._chart_area)
        canvas.draw()
        canvas.get_tk_widget().grid(row=0, column=0, sticky="nsew")
        self._chart_canvas = canvas
        plt.close(fig)

    # ── Export ─────────────────────────────────────────────────────────────

    def _export_csv(self):
        if self._current_df is None or self._current_df.empty:
            messagebox.showinfo("No Data",
                                "Generate a report first.", parent=self)
            return
        try:
            path = export_csv(self._current_df)
            messagebox.showinfo("Exported",
                                f"CSV saved to:\n{path}", parent=self)
        except Exception as e:
            messagebox.showerror("Export Error", str(e), parent=self)

    def _export_pdf(self):
        if self._current_df is None or self._current_df.empty:
            messagebox.showinfo("No Data",
                                "Generate a report first.", parent=self)
            return
        try:
            t     = self._type_var.get()
            df, title = self._get_report(t)
            path  = export_pdf(
                df,
                title=f"{t} Attendance Report — Haramaya University",
            )
            messagebox.showinfo("Exported",
                                f"PDF saved to:\n{path}", parent=self)
        except Exception as e:
            messagebox.showerror("Export Error", str(e), parent=self)
