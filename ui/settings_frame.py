"""
ui/settings_frame.py
--------------------
Application settings: change own password, view system info,
configure recognition threshold.
"""

import customtkinter as ctk
from tkinter import messagebox
import os

from config.settings import (
    COLOR_PRIMARY, COLOR_CARD_BG,
    FONT_FAMILY, FONT_SIZE_H1, FONT_SIZE_H3, FONT_SIZE_BODY, FONT_SIZE_SMALL,
    DATABASE_PATH, EXPORTS_DIR, RECOGNITION_THRESHOLD,
)
from services.auth_service import AuthService, AuthenticationError
from database.models import User


class SettingsFrame(ctk.CTkFrame):

    def __init__(self, parent, current_user: User, **kwargs):
        super().__init__(parent, fg_color="transparent", **kwargs)
        self.current_user = current_user
        self.auth_svc = AuthService()
        self._build()

    def on_enter(self):
        pass

    def _build(self):
        self.grid_columnconfigure(0, weight=1)
        self.grid_columnconfigure(1, weight=1)

        ctk.CTkLabel(
            self, text="Settings",
            font=(FONT_FAMILY, FONT_SIZE_H1, "bold"), text_color="#202124",
        ).grid(row=0, column=0, columnspan=2, sticky="w", pady=(0, 16))

        # ── Change password ────────────────────────────────────────────
        pw_card = ctk.CTkFrame(self, fg_color=COLOR_CARD_BG, corner_radius=12)
        pw_card.grid(row=1, column=0, padx=(0, 8), sticky="new")
        ctk.CTkLabel(
            pw_card, text="Change Password",
            font=(FONT_FAMILY, FONT_SIZE_H3, "bold"),
        ).pack(anchor="w", padx=16, pady=(16, 8))

        for label, attr in [
            ("Current Password", "_old_pw"),
            ("New Password", "_new_pw"),
            ("Confirm New Password", "_confirm_pw"),
        ]:
            ctk.CTkLabel(pw_card, text=label, anchor="w",
                         font=(FONT_FAMILY, FONT_SIZE_SMALL)).pack(
                fill="x", padx=16)
            var = ctk.StringVar()
            setattr(self, attr, var)
            ctk.CTkEntry(pw_card, textvariable=var, show="●",
                         height=36, corner_radius=8,
                         font=(FONT_FAMILY, FONT_SIZE_BODY)).pack(
                fill="x", padx=16, pady=(2, 8))

        self._pw_status = ctk.CTkLabel(
            pw_card, text="", font=(FONT_FAMILY, FONT_SIZE_SMALL),
        )
        self._pw_status.pack(padx=16, pady=(0, 4))

        ctk.CTkButton(
            pw_card, text="Update Password", height=36,
            fg_color=COLOR_PRIMARY, hover_color="#1557b0",
            font=(FONT_FAMILY, FONT_SIZE_BODY, "bold"),
            command=self._change_password,
        ).pack(fill="x", padx=16, pady=(0, 16))

        # ── System information ─────────────────────────────────────────
        info_card = ctk.CTkFrame(self, fg_color=COLOR_CARD_BG, corner_radius=12)
        info_card.grid(row=1, column=1, padx=(8, 0), sticky="new")
        ctk.CTkLabel(
            info_card, text="System Information",
            font=(FONT_FAMILY, FONT_SIZE_H3, "bold"),
        ).pack(anchor="w", padx=16, pady=(16, 8))

        db_size = "N/A"
        if os.path.exists(DATABASE_PATH):
            db_size = f"{os.path.getsize(DATABASE_PATH) / 1024:.1f} KB"

        exp_files = len(os.listdir(EXPORTS_DIR)) if os.path.exists(EXPORTS_DIR) else 0

        info_items = [
            ("Logged in as", f"{self.current_user.full_name} ({self.current_user.role})"),
            ("Database", DATABASE_PATH),
            ("Database size", db_size),
            ("Exports folder", EXPORTS_DIR),
            ("Exports generated", str(exp_files)),
            ("Recognition threshold", f"{RECOGNITION_THRESHOLD} (cosine similarity)"),
        ]
        for label, value in info_items:
            row = ctk.CTkFrame(info_card, fg_color="transparent")
            row.pack(fill="x", padx=16, pady=2)
            ctk.CTkLabel(row, text=f"{label}:",
                         font=(FONT_FAMILY, FONT_SIZE_SMALL, "bold"),
                         anchor="w", width=160).pack(side="left")
            ctk.CTkLabel(row, text=value,
                         font=(FONT_FAMILY, FONT_SIZE_SMALL),
                         text_color="#5f6368", anchor="w",
                         wraplength=200).pack(side="left")

        ctk.CTkButton(
            info_card, text="Open Exports Folder", height=36,
            fg_color="#f1f3f4", text_color="#202124",
            hover_color="#e8eaed", border_width=1, border_color="#e0e0e0",
            font=(FONT_FAMILY, FONT_SIZE_BODY),
            command=self._open_exports,
        ).pack(fill="x", padx=16, pady=(16, 16))

    def _change_password(self):
        old = self._old_pw.get()
        new = self._new_pw.get()
        confirm = self._confirm_pw.get()
        if new != confirm:
            self._pw_status.configure(text="New passwords do not match.",
                                      text_color="#ea4335")
            return
        try:
            self.auth_svc.change_password(self.current_user.id, old, new)
            self._pw_status.configure(text="Password updated.", text_color="#34a853")
            self._old_pw.set("")
            self._new_pw.set("")
            self._confirm_pw.set("")
        except (AuthenticationError, ValueError) as e:
            self._pw_status.configure(text=str(e), text_color="#ea4335")

    def _open_exports(self):
        os.makedirs(EXPORTS_DIR, exist_ok=True)
        os.startfile(EXPORTS_DIR)
