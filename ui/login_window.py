"""
ui/login_window.py
------------------
The first screen the user sees. Validates credentials and
hands off to the main application window.
"""

import customtkinter as ctk
from tkinter import messagebox

from config.settings import (
    APP_TITLE,
    COLOR_PRIMARY, COLOR_DANGER,
    FONT_FAMILY, FONT_SIZE_H1, FONT_SIZE_H2, FONT_SIZE_BODY,
)
from services.auth_service import AuthService, AuthenticationError
from database.models import User


class LoginWindow(ctk.CTk):
    """Standalone login window. Destroyed and replaced by MainApp on success."""

    def __init__(self, on_login_success):
        super().__init__()
        self.on_login_success = on_login_success
        self.auth_service = AuthService()

        self.title(f"{APP_TITLE} — Login")
        self.geometry("480x520")
        self.resizable(False, False)
        ctk.set_appearance_mode("light")
        ctk.set_default_color_theme("blue")

        self._build_ui()
        self.after(100, lambda: self.username_entry.focus())

    # ── UI construction ────────────────────────────────────────────────────

    def _build_ui(self):
        self.configure(fg_color="#f8f9fa")
        frame = ctk.CTkFrame(self, corner_radius=16, fg_color="white",
                             width=400, height=460)
        frame.place(relx=0.5, rely=0.5, anchor="center")
        frame.pack_propagate(False)

        # Title
        ctk.CTkLabel(
            frame, text="🎓", font=(FONT_FAMILY, 48),
        ).pack(pady=(36, 4))

        ctk.CTkLabel(
            frame, text="Attendance System",
            font=(FONT_FAMILY, FONT_SIZE_H1, "bold"),
            text_color="#202124",
        ).pack()

        ctk.CTkLabel(
            frame, text="Haramaya University",
            font=(FONT_FAMILY, FONT_SIZE_BODY),
            text_color="#5f6368",
        ).pack(pady=(0, 24))

        # Username
        ctk.CTkLabel(frame, text="Username",
                     font=(FONT_FAMILY, FONT_SIZE_BODY, "bold"),
                     anchor="w").pack(fill="x", padx=40)
        self.username_entry = ctk.CTkEntry(
            frame, placeholder_text="Enter your username",
            height=42, corner_radius=8, font=(FONT_FAMILY, FONT_SIZE_BODY),
        )
        self.username_entry.pack(fill="x", padx=40, pady=(4, 16))

        # Password
        ctk.CTkLabel(frame, text="Password",
                     font=(FONT_FAMILY, FONT_SIZE_BODY, "bold"),
                     anchor="w").pack(fill="x", padx=40)
        self.password_entry = ctk.CTkEntry(
            frame, placeholder_text="Enter your password",
            show="●", height=42, corner_radius=8,
            font=(FONT_FAMILY, FONT_SIZE_BODY),
        )
        self.password_entry.pack(fill="x", padx=40, pady=(4, 8))

        # Error label (hidden until needed)
        self.error_label = ctk.CTkLabel(
            frame, text="", text_color=COLOR_DANGER,
            font=(FONT_FAMILY, 11), wraplength=320,
        )
        self.error_label.pack(pady=(0, 8))

        # Login button
        self.login_btn = ctk.CTkButton(
            frame, text="Sign In", height=44, corner_radius=8,
            font=(FONT_FAMILY, FONT_SIZE_BODY, "bold"),
            fg_color=COLOR_PRIMARY, hover_color="#1557b0",
            command=self._attempt_login,
        )
        self.login_btn.pack(fill="x", padx=40, pady=(0, 16))

        # Hint
        ctk.CTkLabel(
            frame,
            text="Default: admin / Admin@123",
            font=(FONT_FAMILY, 10), text_color="#9aa0a6",
        ).pack()

        # Bind Enter key
        self.bind("<Return>", lambda e: self._attempt_login())

    # ── Authentication ─────────────────────────────────────────────────────

    def _attempt_login(self):
        username = self.username_entry.get().strip()
        password = self.password_entry.get()

        self.error_label.configure(text="")
        self.login_btn.configure(state="disabled", text="Signing in…")
        self.update()

        try:
            user: User = self.auth_service.login(username, password)
            self.login_btn.configure(state="normal", text="Sign In")
            self.on_login_success(user)
        except AuthenticationError as e:
            self.error_label.configure(text=str(e))
            self.login_btn.configure(state="normal", text="Sign In")
            self.password_entry.delete(0, "end")
            self.password_entry.focus()
        except Exception as e:
            self.error_label.configure(text=f"Unexpected error: {e}")
            self.login_btn.configure(state="normal", text="Sign In")
