"""
ui/components/sidebar.py
------------------------
Reusable sidebar navigation widget.
Renders a list of (label, icon, page_key) items and calls a
callback when the user selects a page.
"""

import customtkinter as ctk
from config.settings import (
    COLOR_SIDEBAR_BG, COLOR_SIDEBAR_TEXT, COLOR_PRIMARY,
    FONT_FAMILY, FONT_SIZE_BODY, FONT_SIZE_SMALL,
)

# Map page key → (emoji icon, label text)
NAV_ITEMS = [
    ("dashboard",           "🏠", "Dashboard"),
    ("students",            "👥", "Students"),
    ("courses",             "📚", "Courses"),
    ("face_registration",   "📷", "Face Registration"),
    ("face_recognition",    "🔍", "Face Recognition"),
    ("take_attendance",     "✅", "Take Attendance"),
    ("attendance_records",  "📋", "Attendance Records"),
    ("reports",             "📊", "Reports"),
    ("evaluation",          "🧪", "Evaluation"),
    ("user_management",     "🔧", "User Management"),
    ("settings",            "⚙️",  "Settings"),
]


class Sidebar(ctk.CTkFrame):

    def __init__(self, parent, current_user, on_navigate, on_logout, **kwargs):
        super().__init__(parent, fg_color=COLOR_SIDEBAR_BG,
                         corner_radius=0, width=220, **kwargs)
        self.on_navigate = on_navigate
        self.on_logout   = on_logout
        self.current_user = current_user
        self._buttons: dict = {}
        self._active_key: str = ""

        self.pack_propagate(False)
        self._build()

    def _build(self):
        # App logo / title
        logo_frame = ctk.CTkFrame(self, fg_color="transparent", height=80)
        logo_frame.pack(fill="x", padx=16, pady=(16, 8))
        ctk.CTkLabel(
            logo_frame, text="🎓 Attendance",
            font=(FONT_FAMILY, 15, "bold"), text_color="white",
        ).pack(anchor="w")
        ctk.CTkLabel(
            logo_frame, text="Haramaya University",
            font=(FONT_FAMILY, 10), text_color="#888cb7",
        ).pack(anchor="w")

        # Divider
        ctk.CTkFrame(self, height=1, fg_color="#2a2d4a").pack(fill="x", padx=12)

        # Nav items (admin sees all; lecturer sees subset)
        nav_scroll = ctk.CTkScrollableFrame(
            self, fg_color="transparent", scrollbar_button_color=COLOR_SIDEBAR_BG,
        )
        nav_scroll.pack(fill="both", expand=True, padx=8, pady=8)

        for key, icon, label in NAV_ITEMS:
            # Only admins access user management
            if key == "user_management" and self.current_user.role != "admin":
                continue

            btn = ctk.CTkButton(
                nav_scroll,
                text=f"  {icon}  {label}",
                anchor="w",
                height=40,
                corner_radius=8,
                font=(FONT_FAMILY, FONT_SIZE_BODY),
                fg_color="transparent",
                text_color=COLOR_SIDEBAR_TEXT,
                hover_color="#2a2d4a",
                command=lambda k=key: self._select(k),
            )
            btn.pack(fill="x", pady=2)
            self._buttons[key] = btn

        # Spacer then logout
        ctk.CTkFrame(self, height=1, fg_color="#2a2d4a").pack(fill="x", padx=12)

        user_frame = ctk.CTkFrame(self, fg_color="transparent")
        user_frame.pack(fill="x", padx=12, pady=12)

        ctk.CTkLabel(
            user_frame,
            text=f"👤 {self.current_user.full_name}",
            font=(FONT_FAMILY, FONT_SIZE_SMALL, "bold"),
            text_color="white",
            anchor="w",
        ).pack(fill="x")
        ctk.CTkLabel(
            user_frame,
            text=self.current_user.role.capitalize(),
            font=(FONT_FAMILY, FONT_SIZE_SMALL),
            text_color="#888cb7",
            anchor="w",
        ).pack(fill="x")

        ctk.CTkButton(
            user_frame,
            text="  🚪  Logout",
            anchor="w",
            height=36,
            corner_radius=8,
            font=(FONT_FAMILY, FONT_SIZE_SMALL),
            fg_color="transparent",
            text_color="#f28b82",
            hover_color="#2a2d4a",
            command=self.on_logout,
        ).pack(fill="x", pady=(8, 0))

    def _select(self, key: str):
        # Reset previous active button
        if self._active_key and self._active_key in self._buttons:
            self._buttons[self._active_key].configure(
                fg_color="transparent", font=(FONT_FAMILY, FONT_SIZE_BODY)
            )
        # Highlight new active button
        if key in self._buttons:
            self._buttons[key].configure(
                fg_color=COLOR_PRIMARY, font=(FONT_FAMILY, FONT_SIZE_BODY, "bold")
            )
        self._active_key = key
        self.on_navigate(key)

    def set_active(self, key: str):
        self._select(key)
