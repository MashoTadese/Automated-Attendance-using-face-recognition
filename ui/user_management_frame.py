"""
ui/user_management_frame.py
----------------------------
Admin-only page — full user management:
  - View all users with status
  - Add new user
  - Edit user info (name, email, role)
  - Activate / Deactivate user
  - Reset password
  - Delete user permanently
"""

import customtkinter as ctk
from tkinter import messagebox

from config.settings import (
    COLOR_PRIMARY, COLOR_SUCCESS, COLOR_DANGER, COLOR_WARNING,
    COLOR_CARD_BG, COLOR_BORDER,
    FONT_FAMILY, FONT_SIZE_H1, FONT_SIZE_H3, FONT_SIZE_BODY, FONT_SIZE_SMALL,
)
from services.user_service import UserService
from database.models import User


class UserManagementFrame(ctk.CTkFrame):

    def __init__(self, parent, current_user: User, **kwargs):
        super().__init__(parent, fg_color="transparent", **kwargs)
        self.current_user      = current_user
        self.svc               = UserService()
        self._selected_user_id = None
        self._selected_user    = None
        self._build()

    def on_enter(self):
        self._load_users()

    # ── Layout ─────────────────────────────────────────────────────────────

    def _build(self):
        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(1, weight=1)

        # ── Header ──────────────────────────────────────────────────────
        hdr = ctk.CTkFrame(self, fg_color="transparent")
        hdr.grid(row=0, column=0, sticky="ew", pady=(0, 12))

        ctk.CTkLabel(
            hdr, text="User Management",
            font=(FONT_FAMILY, FONT_SIZE_H1, "bold"), text_color="#202124",
        ).pack(side="left")

        ctk.CTkButton(
            hdr, text="+ Add User", width=130, height=38,
            fg_color=COLOR_PRIMARY, hover_color="#1557b0",
            font=(FONT_FAMILY, FONT_SIZE_BODY, "bold"),
            command=self._open_add_dialog,
        ).pack(side="right")

        ctk.CTkButton(
            hdr, text="🔄 Refresh", width=100, height=38,
            fg_color=COLOR_CARD_BG, text_color="#202124",
            hover_color="#e8eaed", border_width=1, border_color=COLOR_BORDER,
            font=(FONT_FAMILY, FONT_SIZE_BODY),
            command=self._load_users,
        ).pack(side="right", padx=(0, 8))

        # ── Main area: user cards + detail panel ─────────────────────────
        main = ctk.CTkFrame(self, fg_color="transparent")
        main.grid(row=1, column=0, sticky="nsew")
        main.grid_columnconfigure(0, weight=1)
        main.grid_columnconfigure(1, weight=0)
        main.grid_rowconfigure(0, weight=1)

        # User list (left)
        list_card = ctk.CTkFrame(main, fg_color=COLOR_CARD_BG, corner_radius=12)
        list_card.grid(row=0, column=0, padx=(0, 8), sticky="nsew")
        list_card.grid_rowconfigure(1, weight=1)
        list_card.grid_columnconfigure(0, weight=1)

        ctk.CTkLabel(
            list_card, text="All Users",
            font=(FONT_FAMILY, FONT_SIZE_H3, "bold"),
        ).grid(row=0, column=0, sticky="w", padx=16, pady=(16, 8))

        self._user_scroll = ctk.CTkScrollableFrame(
            list_card, fg_color="transparent",
        )
        self._user_scroll.grid(row=1, column=0, sticky="nsew",
                               padx=8, pady=(0, 12))

        # Detail / action panel (right)
        self._detail_card = ctk.CTkFrame(
            main, fg_color=COLOR_CARD_BG, corner_radius=12, width=300,
        )
        self._detail_card.grid(row=0, column=1, padx=(8, 0), sticky="nsew")
        self._detail_card.grid_propagate(False)
        self._detail_card.grid_columnconfigure(0, weight=1)
        self._build_detail_panel()

    def _build_detail_panel(self):
        """Right panel — shows selected user info and action buttons."""
        pad = {"padx": 20, "pady": 4}

        ctk.CTkLabel(
            self._detail_card, text="User Details",
            font=(FONT_FAMILY, FONT_SIZE_H3, "bold"),
        ).grid(row=0, column=0, sticky="w", padx=20, pady=(16, 8))

        # Info labels
        self._info_name  = self._info_row("Full Name", 1)
        self._info_user  = self._info_row("Username",  2)
        self._info_role  = self._info_row("Role",      3)
        self._info_email = self._info_row("Email",     4)
        self._info_status= self._info_row("Status",    5)

        # Divider
        ctk.CTkFrame(
            self._detail_card, height=1, fg_color=COLOR_BORDER,
        ).grid(row=6, column=0, sticky="ew", padx=20, pady=12)

        ctk.CTkLabel(
            self._detail_card, text="Actions",
            font=(FONT_FAMILY, FONT_SIZE_H3, "bold"),
        ).grid(row=7, column=0, sticky="w", padx=20, pady=(0, 8))

        # Action buttons — one per row, full width
        btn_cfg = dict(height=38, corner_radius=8,
                       font=(FONT_FAMILY, FONT_SIZE_BODY, "bold"),
                       state="disabled")

        self._edit_btn = ctk.CTkButton(
            self._detail_card, text="✏️  Edit Information",
            fg_color=COLOR_PRIMARY, hover_color="#1557b0",
            command=self._open_edit_dialog, **btn_cfg,
        )
        self._edit_btn.grid(row=8, column=0, sticky="ew", padx=20, pady=3)

        self._toggle_btn = ctk.CTkButton(
            self._detail_card, text="🚫  Deactivate User",
            fg_color=COLOR_WARNING, hover_color="#f9a825",
            text_color="#202124",
            command=self._toggle_active, **btn_cfg,
        )
        self._toggle_btn.grid(row=9, column=0, sticky="ew", padx=20, pady=3)

        self._reset_btn = ctk.CTkButton(
            self._detail_card, text="🔑  Reset Password",
            fg_color="#5f6368", hover_color="#3c4043",
            command=self._reset_password, **btn_cfg,
        )
        self._reset_btn.grid(row=10, column=0, sticky="ew", padx=20, pady=3)

        self._delete_btn = ctk.CTkButton(
            self._detail_card, text="🗑  Delete User",
            fg_color=COLOR_DANGER, hover_color="#c5392e",
            command=self._delete_user, **btn_cfg,
        )
        self._delete_btn.grid(row=11, column=0, sticky="ew", padx=20, pady=(3, 20))

        # Hint when nothing selected
        self._hint_label = ctk.CTkLabel(
            self._detail_card,
            text="← Click a user\nto see options",
            font=(FONT_FAMILY, FONT_SIZE_SMALL),
            text_color="#9aa0a6",
        )
        self._hint_label.grid(row=12, column=0, padx=20, pady=8)

    def _info_row(self, label: str, row: int) -> ctk.CTkLabel:
        """Creates a label+value pair in the detail panel. Returns the value label."""
        ctk.CTkLabel(
            self._detail_card, text=f"{label}:",
            font=(FONT_FAMILY, FONT_SIZE_SMALL, "bold"),
            text_color="#5f6368", anchor="w",
        ).grid(row=row, column=0, sticky="w", padx=20, pady=(4, 0))
        val = ctk.CTkLabel(
            self._detail_card, text="—",
            font=(FONT_FAMILY, FONT_SIZE_BODY),
            text_color="#202124", anchor="w",
        )
        val.grid(row=row, column=0, sticky="w", padx=100, pady=(4, 0))
        return val

    # ── Load users ─────────────────────────────────────────────────────────

    def _load_users(self):
        for w in self._user_scroll.winfo_children():
            w.destroy()

        users = self.svc.list_users()
        self._user_count = len(users)

        if not users:
            ctk.CTkLabel(
                self._user_scroll, text="No users found.",
                font=(FONT_FAMILY, FONT_SIZE_BODY), text_color="#9aa0a6",
            ).pack(pady=20)
            return

        for u in users:
            self._make_user_card(u)

        # Reset selection
        self._selected_user_id = None
        self._selected_user    = None
        self._clear_detail()

    def _make_user_card(self, u: User):
        """One card per user in the scrollable list."""
        is_me     = u.id == self.current_user.id
        is_active = u.is_active

        bg     = "#f0f7ff" if is_me else ("#f8f9fa" if is_active else "#fce8e6")
        border = COLOR_PRIMARY if is_me else (COLOR_BORDER if is_active else COLOR_DANGER)

        card = ctk.CTkFrame(
            self._user_scroll, fg_color=bg,
            corner_radius=10, border_width=1, border_color=border,
        )
        card.pack(fill="x", pady=4, padx=4)
        card.grid_columnconfigure(1, weight=1)

        # Role icon
        role_icon = "👑" if u.role == "admin" else "👨‍🏫"
        ctk.CTkLabel(
            card, text=role_icon, font=(FONT_FAMILY, 22),
        ).grid(row=0, column=0, rowspan=2, padx=(12, 8), pady=8)

        # Name + username
        ctk.CTkLabel(
            card,
            text=f"{u.full_name}" + ("  (You)" if is_me else ""),
            font=(FONT_FAMILY, FONT_SIZE_BODY, "bold"),
            text_color="#202124", anchor="w",
        ).grid(row=0, column=1, sticky="w", pady=(8, 0))

        ctk.CTkLabel(
            card,
            text=f"@{u.username}  •  {u.role.capitalize()}",
            font=(FONT_FAMILY, FONT_SIZE_SMALL),
            text_color="#5f6368", anchor="w",
        ).grid(row=1, column=1, sticky="w", pady=(0, 8))

        # Status badge
        status_text  = "Active"   if is_active else "Inactive"
        status_color = COLOR_SUCCESS if is_active else COLOR_DANGER
        ctk.CTkLabel(
            card, text=status_text,
            font=(FONT_FAMILY, 10, "bold"),
            text_color=status_color,
        ).grid(row=0, column=2, padx=12, pady=(8, 0), sticky="e")

        # Click to select
        for widget in [card] + card.winfo_children():
            try:
                widget.bind("<Button-1>",
                            lambda e, uid=u.id: self._select_user(uid))
            except Exception:
                pass

        # Highlight if selected
        if self._selected_user_id == u.id:
            card.configure(border_color=COLOR_PRIMARY, border_width=2)

    # ── Selection ──────────────────────────────────────────────────────────

    def _select_user(self, user_id: int):
        self._selected_user_id = user_id
        u = self.svc.get_user(user_id)
        if u is None:
            return
        self._selected_user = u
        self._update_detail(u)
        # Refresh cards to show highlight
        self._load_users_keep_selection()

    def _load_users_keep_selection(self):
        """Reload the card list without resetting the selection."""
        for w in self._user_scroll.winfo_children():
            w.destroy()
        users = self.svc.list_users()
        for u in users:
            self._make_user_card(u)

    def _update_detail(self, u: User):
        """Fill the right panel with the selected user's info."""
        self._info_name.configure(text=u.full_name)
        self._info_user.configure(text=f"@{u.username}")
        self._info_role.configure(
            text=u.role.capitalize(),
            text_color=COLOR_PRIMARY if u.role == "admin" else "#202124",
        )
        self._info_email.configure(text=u.email or "—")
        self._info_status.configure(
            text="Active" if u.is_active else "Inactive",
            text_color=COLOR_SUCCESS if u.is_active else COLOR_DANGER,
        )
        self._hint_label.configure(text="")

        # Enable all buttons
        for btn in [self._edit_btn, self._reset_btn, self._delete_btn,
                    self._toggle_btn]:
            btn.configure(state="normal")

        # Toggle button changes label based on current status
        if u.is_active:
            self._toggle_btn.configure(
                text="🚫  Deactivate User",
                fg_color=COLOR_WARNING, hover_color="#f9a825",
                text_color="#202124",
            )
        else:
            self._toggle_btn.configure(
                text="✅  Activate User",
                fg_color=COLOR_SUCCESS, hover_color="#2d8a4e",
                text_color="white",
            )

        # Disable delete/deactivate for yourself
        if u.id == self.current_user.id:
            self._delete_btn.configure(state="disabled")
            self._toggle_btn.configure(state="disabled")

    def _clear_detail(self):
        for lbl in [self._info_name, self._info_user, self._info_role,
                    self._info_email, self._info_status]:
            lbl.configure(text="—", text_color="#202124")
        for btn in [self._edit_btn, self._reset_btn,
                    self._delete_btn, self._toggle_btn]:
            btn.configure(state="disabled")
        self._hint_label.configure(text="← Click a user\nto see options")

    # ── Actions ────────────────────────────────────────────────────────────

    def _open_add_dialog(self):
        UserDialog(self, title="Add New User", on_save=self._save_new)

    def _open_edit_dialog(self):
        if self._selected_user is None:
            return
        UserDialog(self, title="Edit User",
                   user=self._selected_user, on_save=self._save_edit)

    def _save_new(self, data: dict):
        try:
            self.svc.create_user(**data)
            self._load_users()
            messagebox.showinfo("Success", "User created successfully.", parent=self)
        except ValueError as e:
            messagebox.showerror("Error", str(e), parent=self)

    def _save_edit(self, data: dict):
        if self._selected_user_id is None:
            return
        try:
            self.svc.update_user(self._selected_user_id, **data)
            self._load_users()
            # Refresh detail panel
            u = self.svc.get_user(self._selected_user_id)
            if u:
                self._selected_user = u
                self._update_detail(u)
            messagebox.showinfo("Success", "User updated.", parent=self)
        except ValueError as e:
            messagebox.showerror("Error", str(e), parent=self)

    def _toggle_active(self):
        if self._selected_user is None:
            return
        u = self._selected_user
        if u.is_active:
            # Deactivate
            if not messagebox.askyesno(
                "Deactivate User",
                f"Deactivate '{u.username}'?\n\n"
                "They will not be able to log in until reactivated.",
                parent=self,
            ):
                return
            try:
                self.svc.deactivate_user(u.id)
                self._load_users()
                messagebox.showinfo("Done", f"'{u.username}' deactivated.", parent=self)
            except ValueError as e:
                messagebox.showerror("Error", str(e), parent=self)
        else:
            # Reactivate
            if not messagebox.askyesno(
                "Activate User",
                f"Reactivate '{u.username}'?\n\nThey will be able to log in again.",
                parent=self,
            ):
                return
            try:
                self.svc.activate_user(u.id)
                self._load_users()
                messagebox.showinfo("Done", f"'{u.username}' activated.", parent=self)
            except ValueError as e:
                messagebox.showerror("Error", str(e), parent=self)

    def _reset_password(self):
        if self._selected_user is None:
            return
        PasswordResetDialog(
            self,
            username=self._selected_user.username,
            on_confirm=self._do_reset,
        )

    def _do_reset(self, new_pw: str):
        try:
            self.svc.admin_reset_password(self._selected_user_id, new_pw)
            messagebox.showinfo(
                "Done",
                f"Password for '{self._selected_user.username}' has been reset.",
                parent=self,
            )
        except ValueError as e:
            messagebox.showerror("Error", str(e), parent=self)

    def _delete_user(self):
        if self._selected_user is None:
            return
        u = self._selected_user
        confirm = messagebox.askyesno(
            "Delete User",
            f"Permanently delete user '{u.username}' ({u.full_name})?\n\n"
            "⚠️  This cannot be undone.\n"
            "Their attendance records will be preserved.",
            parent=self,
        )
        if confirm:
            try:
                self.svc.delete_user(u.id, self.current_user.id)
                self._selected_user_id = None
                self._selected_user    = None
                self._load_users()
                messagebox.showinfo(
                    "Deleted",
                    f"User '{u.username}' permanently deleted.",
                    parent=self,
                )
            except ValueError as e:
                messagebox.showerror("Error", str(e), parent=self)


# ── Add / Edit User Dialog ──────────────────────────────────────────────────

class UserDialog(ctk.CTkToplevel):

    def __init__(self, parent, title: str, on_save, user: User = None):
        super().__init__(parent)
        self.title(title)
        self.geometry("460x500")
        self.resizable(False, False)
        self.grab_set()
        self.after(50, self.lift)
        self.on_save = on_save
        self.user    = user
        self._build()
        if user:
            self._populate(user)

    def _build(self):
        self.configure(fg_color="#f8f9fa")
        self.grid_rowconfigure(0, weight=0)
        self.grid_rowconfigure(1, weight=1)
        self.grid_rowconfigure(2, weight=0)
        self.grid_columnconfigure(0, weight=1)

        ctk.CTkLabel(
            self, text=self.title(),
            font=(FONT_FAMILY, FONT_SIZE_H3, "bold"), text_color="#202124",
        ).grid(row=0, column=0, sticky="w", padx=32, pady=(24, 8))

        # Scrollable form
        scroll = ctk.CTkScrollableFrame(self, fg_color="transparent")
        scroll.grid(row=1, column=0, sticky="nsew", padx=16)
        scroll.grid_columnconfigure(0, weight=1)

        def field(label, key, show="", disabled=False):
            ctk.CTkLabel(scroll, text=label, anchor="w",
                         font=(FONT_FAMILY, FONT_SIZE_SMALL)
                         ).pack(fill="x", padx=16, pady=(6, 1))
            var = ctk.StringVar()
            ctk.CTkEntry(
                scroll, textvariable=var, height=38,
                corner_radius=8, show=show,
                state="disabled" if disabled else "normal",
                font=(FONT_FAMILY, FONT_SIZE_BODY),
            ).pack(fill="x", padx=16, pady=(0, 2))
            return var

        self._v_fullname = field("Full Name")
        self._v_username = field(
            "Username",
            disabled=self.user is not None,   # username not editable on edit
        )
        self._v_email    = field("Email (optional)")

        if self.user is None:
            self._v_password = field("Password", show="●")
        else:
            self._v_password = None

        ctk.CTkLabel(scroll, text="Role", anchor="w",
                     font=(FONT_FAMILY, FONT_SIZE_SMALL)
                     ).pack(fill="x", padx=16, pady=(6, 1))
        self._v_role = ctk.StringVar(value="Lecturer")
        ctk.CTkOptionMenu(
            scroll, variable=self._v_role,
            values=["Lecturer", "Admin"],
            height=38, font=(FONT_FAMILY, FONT_SIZE_BODY),
        ).pack(fill="x", padx=16, pady=(0, 8))

        # Bottom buttons — always visible
        btn_bar = ctk.CTkFrame(self, fg_color="white",
                               border_width=1, border_color=COLOR_BORDER,
                               corner_radius=0)
        btn_bar.grid(row=2, column=0, sticky="ew")

        ctk.CTkButton(
            btn_bar, text="Cancel", width=110, height=42,
            fg_color="#f1f3f4", text_color="#202124", hover_color="#e8eaed",
            font=(FONT_FAMILY, FONT_SIZE_BODY),
            command=self.destroy,
        ).pack(side="right", padx=16, pady=12)

        ctk.CTkButton(
            btn_bar, text="💾  Save", width=140, height=42,
            fg_color=COLOR_PRIMARY, hover_color="#1557b0",
            font=(FONT_FAMILY, FONT_SIZE_BODY, "bold"),
            command=self._submit,
        ).pack(side="right", padx=(0, 8), pady=12)

    def _populate(self, u: User):
        self._v_fullname.set(u.full_name)
        self._v_username.set(u.username)
        self._v_email.set(u.email or "")
        self._v_role.set(u.role.capitalize())

    def _submit(self):
        full_name = self._v_fullname.get().strip()
        username  = self._v_username.get().strip()
        email     = self._v_email.get().strip() or None
        role      = self._v_role.get().lower()

        if not full_name:
            messagebox.showerror("Error", "Full name is required.", parent=self)
            return
        if not username:
            messagebox.showerror("Error", "Username is required.", parent=self)
            return

        data = {"full_name": full_name, "username": username,
                "email": email, "role": role}

        if self.user is None:
            pw = self._v_password.get() if self._v_password else ""
            if len(pw) < 6:
                messagebox.showerror(
                    "Weak Password", "Password must be at least 6 characters.",
                    parent=self)
                return
            data["password"] = pw

        if self.on_save:
            self.on_save(data)
        self.destroy()


# ── Password Reset Dialog ───────────────────────────────────────────────────

class PasswordResetDialog(ctk.CTkToplevel):

    def __init__(self, parent, username: str, on_confirm):
        super().__init__(parent)
        self.title("Reset Password")
        self.geometry("400x280")
        self.resizable(False, False)
        self.grab_set()
        self.after(50, self.lift)
        self.on_confirm = on_confirm
        self._build(username)

    def _build(self, username: str):
        self.configure(fg_color="#f8f9fa")

        ctk.CTkLabel(
            self, text=f"Reset password for @{username}",
            font=(FONT_FAMILY, FONT_SIZE_H3, "bold"),
        ).pack(anchor="w", padx=32, pady=(24, 16))

        ctk.CTkLabel(self, text="New Password", anchor="w",
                     font=(FONT_FAMILY, FONT_SIZE_SMALL)
                     ).pack(fill="x", padx=32)
        self._pw1 = ctk.StringVar()
        ctk.CTkEntry(self, textvariable=self._pw1, show="●",
                     height=38, corner_radius=8,
                     font=(FONT_FAMILY, FONT_SIZE_BODY)
                     ).pack(fill="x", padx=32, pady=(2, 8))

        ctk.CTkLabel(self, text="Confirm New Password", anchor="w",
                     font=(FONT_FAMILY, FONT_SIZE_SMALL)
                     ).pack(fill="x", padx=32)
        self._pw2 = ctk.StringVar()
        ctk.CTkEntry(self, textvariable=self._pw2, show="●",
                     height=38, corner_radius=8,
                     font=(FONT_FAMILY, FONT_SIZE_BODY)
                     ).pack(fill="x", padx=32, pady=(2, 16))

        btn_row = ctk.CTkFrame(self, fg_color="transparent")
        btn_row.pack(fill="x", padx=32)
        ctk.CTkButton(
            btn_row, text="Cancel", width=100, height=38,
            fg_color="#f1f3f4", text_color="#202124", hover_color="#e8eaed",
            font=(FONT_FAMILY, FONT_SIZE_BODY),
            command=self.destroy,
        ).pack(side="right", padx=(8, 0))
        ctk.CTkButton(
            btn_row, text="🔑 Reset", width=120, height=38,
            fg_color=COLOR_PRIMARY, hover_color="#1557b0",
            font=(FONT_FAMILY, FONT_SIZE_BODY, "bold"),
            command=self._submit,
        ).pack(side="right")

    def _submit(self):
        pw1, pw2 = self._pw1.get(), self._pw2.get()
        if pw1 != pw2:
            messagebox.showerror("Mismatch",
                                 "Passwords do not match.", parent=self)
            return
        if len(pw1) < 6:
            messagebox.showerror("Too Short",
                                 "Password must be at least 6 characters.", parent=self)
            return
        self.on_confirm(pw1)
        self.destroy()
