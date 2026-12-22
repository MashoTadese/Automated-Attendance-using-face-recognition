"""
services/user_service.py
------------------------
Administrator functions for managing user accounts.
"""

from typing import List, Optional
from database.connection import get_connection
from database.models import User
from services.auth_service import AuthService


class UserService:

    def create_user(self, username: str, password: str, full_name: str,
                    role: str, email: str = None) -> int:
        username  = (username or "").strip()
        full_name = (full_name or "").strip()
        role      = (role or "").strip().lower()

        if not username:
            raise ValueError("Username is required.")
        if not full_name:
            raise ValueError("Full name is required.")
        if role not in ("admin", "lecturer"):
            raise ValueError("Role must be 'admin' or 'lecturer'.")
        if len(password) < 6:
            raise ValueError("Password must be at least 6 characters.")

        pw_hash = AuthService.hash_password(password)
        with get_connection() as conn:
            dup = conn.execute(
                "SELECT 1 FROM users WHERE username = ? COLLATE NOCASE;",
                (username,),
            ).fetchone()
            if dup:
                raise ValueError(f"Username '{username}' already exists.")
            cur = conn.execute(
                "INSERT INTO users (username, password_hash, full_name, role, email) "
                "VALUES (?, ?, ?, ?, ?);",
                (username, pw_hash, full_name, role, email),
            )
            return cur.lastrowid

    def list_users(self, active_only: bool = False) -> List[User]:
        query = "SELECT * FROM users"
        if active_only:
            query += " WHERE is_active = 1"
        query += " ORDER BY role, full_name COLLATE NOCASE;"
        with get_connection() as conn:
            rows = conn.execute(query).fetchall()
        return [self._row_to_user(r) for r in rows]

    def get_user(self, user_id: int) -> Optional[User]:
        with get_connection() as conn:
            row = conn.execute(
                "SELECT * FROM users WHERE id = ?;", (user_id,)
            ).fetchone()
        return self._row_to_user(row) if row else None

    def update_user(self, user_id: int, **fields):
        allowed = {"full_name", "email", "role", "is_active"}
        updates = {k: v for k, v in fields.items() if k in allowed}
        if not updates:
            return
        if "role" in updates and updates["role"] not in ("admin", "lecturer"):
            raise ValueError("Invalid role.")
        set_clause = ", ".join(f"{k} = ?" for k in updates)
        params = list(updates.values()) + [user_id]
        with get_connection() as conn:
            conn.execute(f"UPDATE users SET {set_clause} WHERE id = ?;", params)

    def deactivate_user(self, user_id: int):
        with get_connection() as conn:
            # Refuse to deactivate the last admin
            row = conn.execute(
                "SELECT role FROM users WHERE id = ?;", (user_id,)
            ).fetchone()
            if row and row["role"] == "admin":
                count = conn.execute(
                    "SELECT COUNT(*) AS n FROM users WHERE role='admin' AND is_active=1;"
                ).fetchone()["n"]
                if count <= 1:
                    raise ValueError("Cannot deactivate the last active administrator.")
            conn.execute(
                "UPDATE users SET is_active = 0 WHERE id = ?;", (user_id,)
            )

    def activate_user(self, user_id: int):
        """Re-enable a previously deactivated user."""
        with get_connection() as conn:
            row = conn.execute(
                "SELECT 1 FROM users WHERE id = ?;", (user_id,)
            ).fetchone()
            if row is None:
                raise ValueError("User not found.")
            conn.execute(
                "UPDATE users SET is_active = 1 WHERE id = ?;", (user_id,)
            )

    def delete_user(self, user_id: int, current_user_id: int):
        """Permanently delete a user. Cannot delete yourself or the last admin."""
        if user_id == current_user_id:
            raise ValueError("You cannot delete your own account.")
        with get_connection() as conn:
            row = conn.execute(
                "SELECT role, username FROM users WHERE id = ?;", (user_id,)
            ).fetchone()
            if row is None:
                raise ValueError("User not found.")
            if row["role"] == "admin":
                count = conn.execute(
                    "SELECT COUNT(*) AS n FROM users WHERE role='admin';"
                ).fetchone()["n"]
                if count <= 1:
                    raise ValueError("Cannot delete the last administrator.")
            conn.execute("DELETE FROM users WHERE id = ?;", (user_id,))

    def admin_reset_password(self, user_id: int, new_password: str):
        """Admin can reset any user's password without knowing the old one."""
        if len(new_password) < 6:
            raise ValueError("Password must be at least 6 characters.")
        pw_hash = AuthService.hash_password(new_password)
        with get_connection() as conn:
            conn.execute(
                "UPDATE users SET password_hash = ? WHERE id = ?;",
                (pw_hash, user_id),
            )

    @staticmethod
    def _row_to_user(row) -> User:
        return User(
            id=row["id"], username=row["username"], full_name=row["full_name"],
            role=row["role"], email=row["email"], is_active=bool(row["is_active"]),
            created_at=row["created_at"],
        )
