"""
ui/dashboard_frame.py
---------------------
Dashboard: live statistics cards + a 30-day attendance bar chart.
"""

import tkinter as tk
import customtkinter as ctk
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
from datetime import datetime

from config.settings import (
    COLOR_PRIMARY, COLOR_SUCCESS, COLOR_WARNING, COLOR_DANGER,
    COLOR_CARD_BG, FONT_FAMILY, FONT_SIZE_H1, FONT_SIZE_H2,
    FONT_SIZE_H3, FONT_SIZE_BODY, FONT_SIZE_SMALL,
)
from services.student_service import StudentService
from services.attendance_service import AttendanceService
from services.course_service import CourseService
from services.report_service import ReportService
from database.models import User


class DashboardFrame(ctk.CTkFrame):

    def __init__(self, parent, current_user: User, **kwargs):
        super().__init__(parent, fg_color="transparent", **kwargs)
        self.current_user = current_user
        self.student_svc  = StudentService()
        self.att_svc      = AttendanceService()
        self.course_svc   = CourseService()
        self.report_svc   = ReportService()
        self._chart_canvas = None
        self._build()

    def on_enter(self):
        """Called whenever the user navigates to this page — refresh data."""
        self._refresh_stats()
        self._refresh_chart()
        self._refresh_recent()

    def _build(self):
        self.grid_columnconfigure(0, weight=1)

        # Header
        hdr = ctk.CTkFrame(self, fg_color="transparent")
        hdr.grid(row=0, column=0, sticky="ew", pady=(0, 16))
        ctk.CTkLabel(
            hdr, text="Dashboard",
            font=(FONT_FAMILY, FONT_SIZE_H1, "bold"),
            text_color="#202124",
        ).pack(side="left")
        self._time_label = ctk.CTkLabel(
            hdr, text="", font=(FONT_FAMILY, FONT_SIZE_BODY), text_color="#5f6368"
        )
        self._time_label.pack(side="right")
        self._tick_clock()

        # Stats cards row
        cards_frame = ctk.CTkFrame(self, fg_color="transparent")
        cards_frame.grid(row=1, column=0, sticky="ew", pady=(0, 16))
        for i in range(4):
            cards_frame.grid_columnconfigure(i, weight=1)

        self._stat_widgets = {}
        stats_config = [
            ("students",  "Total Students",   "👥", COLOR_PRIMARY),
            ("sessions",  "Total Sessions",   "📋", COLOR_SUCCESS),
            ("present",   "Present Today",    "✅", COLOR_SUCCESS),
            ("absent",    "Absent Today",     "❌", COLOR_DANGER),
        ]
        for col, (key, label, icon, color) in enumerate(stats_config):
            card = self._make_stat_card(cards_frame, label, icon, color)
            card.grid(row=0, column=col, padx=6, sticky="ew")
            self._stat_widgets[key] = card

        # Bottom row: chart + recent activity
        bottom = ctk.CTkFrame(self, fg_color="transparent")
        bottom.grid(row=2, column=0, sticky="nsew")
        bottom.grid_columnconfigure(0, weight=3)
        bottom.grid_columnconfigure(1, weight=2)
        bottom.grid_rowconfigure(0, weight=1)
        self.grid_rowconfigure(2, weight=1)

        # Chart card
        self._chart_card = ctk.CTkFrame(
            bottom, fg_color=COLOR_CARD_BG, corner_radius=12,
        )
        self._chart_card.grid(row=0, column=0, padx=(0, 8), sticky="nsew")

        ctk.CTkLabel(
            self._chart_card, text="Attendance — Last 30 Days",
            font=(FONT_FAMILY, FONT_SIZE_H3, "bold"), text_color="#202124",
        ).pack(anchor="w", padx=16, pady=(12, 4))

        self._chart_placeholder = ctk.CTkLabel(
            self._chart_card, text="Loading…",
            font=(FONT_FAMILY, FONT_SIZE_BODY), text_color="#9aa0a6",
        )
        self._chart_placeholder.pack(expand=True)

        # Recent activity card
        recent_card = ctk.CTkFrame(
            bottom, fg_color=COLOR_CARD_BG, corner_radius=12,
        )
        recent_card.grid(row=0, column=1, padx=(8, 0), sticky="nsew")
        ctk.CTkLabel(
            recent_card, text="Recent Activity",
            font=(FONT_FAMILY, FONT_SIZE_H3, "bold"), text_color="#202124",
        ).pack(anchor="w", padx=16, pady=(12, 4))
        self._recent_scroll = ctk.CTkScrollableFrame(
            recent_card, fg_color="transparent",
        )
        self._recent_scroll.pack(fill="both", expand=True, padx=8, pady=8)

    # ── Stat card factory ──────────────────────────────────────────────────

    def _make_stat_card(self, parent, label, icon, color) -> ctk.CTkFrame:
        card = ctk.CTkFrame(
            parent, fg_color=COLOR_CARD_BG, corner_radius=12, height=100,
        )
        card.pack_propagate(False)

        inner = ctk.CTkFrame(card, fg_color="transparent")
        inner.pack(expand=True, fill="both", padx=16, pady=12)

        ctk.CTkLabel(
            inner, text=icon,
            font=(FONT_FAMILY, 28),
        ).pack(side="left", padx=(0, 12))

        txt = ctk.CTkFrame(inner, fg_color="transparent")
        txt.pack(side="left", fill="y")

        num_lbl = ctk.CTkLabel(
            txt, text="—",
            font=(FONT_FAMILY, 26, "bold"), text_color=color,
        )
        num_lbl.pack(anchor="w")
        ctk.CTkLabel(
            txt, text=label,
            font=(FONT_FAMILY, FONT_SIZE_SMALL), text_color="#5f6368",
        ).pack(anchor="w")

        # Store a reference so we can update the number
        card._num_label = num_lbl
        return card

    # ── Data refresh ───────────────────────────────────────────────────────

    def _refresh_stats(self):
        total_students = self.student_svc.total_students()
        total_sessions = self.att_svc.total_sessions()
        present        = self.att_svc.present_today()
        absent         = max(0, total_students - present)

        self._stat_widgets["students"]._num_label.configure(text=str(total_students))
        self._stat_widgets["sessions"]._num_label.configure(text=str(total_sessions))
        self._stat_widgets["present"]._num_label.configure(text=str(present))
        self._stat_widgets["absent"]._num_label.configure(text=str(absent))

    def _refresh_chart(self):
        df = self.report_svc.daily_counts_last_n(30)
        if self._chart_canvas:
            self._chart_canvas.get_tk_widget().destroy()
            self._chart_canvas = None
        self._chart_placeholder.pack_forget()

        fig, ax = plt.subplots(figsize=(5, 3), dpi=96)
        fig.patch.set_facecolor("white")
        ax.set_facecolor("white")

        if not df.empty:
            ax.bar(df["date"], df["count"],
                   color=COLOR_PRIMARY, width=0.6, alpha=0.85)
            ax.set_xticks(range(0, len(df), max(1, len(df)//6)))
            ax.set_xticklabels(
                [df["date"].iloc[i] for i in range(0, len(df), max(1, len(df)//6))],
                rotation=30, ha="right", fontsize=8,
            )
        else:
            ax.text(0.5, 0.5, "No attendance data yet",
                    ha="center", va="center", fontsize=10,
                    color="#9aa0a6", transform=ax.transAxes)

        ax.set_ylabel("Students Present", fontsize=8)
        ax.tick_params(labelsize=8)
        ax.spines["top"].set_visible(False)
        ax.spines["right"].set_visible(False)
        fig.tight_layout(pad=1.5)

        canvas = FigureCanvasTkAgg(fig, master=self._chart_card)
        canvas.draw()
        canvas.get_tk_widget().pack(fill="both", expand=True, padx=8, pady=(0, 8))
        self._chart_canvas = canvas
        plt.close(fig)

    def _refresh_recent(self):
        for w in self._recent_scroll.winfo_children():
            w.destroy()
        records = self.att_svc.recent_records(limit=12)
        if not records:
            ctk.CTkLabel(
                self._recent_scroll, text="No recent activity.",
                font=(FONT_FAMILY, FONT_SIZE_SMALL), text_color="#9aa0a6",
            ).pack(pady=8)
            return
        for rec in records:
            row = ctk.CTkFrame(
                self._recent_scroll, fg_color="#f8f9fa", corner_radius=6, height=56,
            )
            row.pack(fill="x", pady=3)
            row.pack_propagate(False)

            ctk.CTkLabel(
                row,
                text=f"✅  {rec['full_name']}",
                font=(FONT_FAMILY, FONT_SIZE_SMALL, "bold"),
                anchor="w",
            ).pack(anchor="w", padx=10, pady=(6, 0))
            ctk.CTkLabel(
                row,
                text=f"{rec['course_name']}  •  {str(rec['recognized_at'])[:16]}",
                font=(FONT_FAMILY, 10),
                text_color="#5f6368", anchor="w",
            ).pack(anchor="w", padx=10)

    def _tick_clock(self):
        self._time_label.configure(
            text=datetime.now().strftime("%A, %d %B %Y  %H:%M:%S")
        )
        self.after(1000, self._tick_clock)
