"""
services/auth_service.py
------------------------
Authentication and session management.

Passwords are stored as bcrypt hashes — plaintext is never persisted.
Role-based access: 'admin' has unrestricted access, 'lecturer' has
limited access to their own sessions and reports.
"""

import bcrypt
from typing import Optional

from config.settings import BCRYPT_ROUNDS
from database.connection import get_connection
from database.models import User


class AuthenticationError(Exception):
    pass


class AuthService:

    def login(self, username: str, password: str) -> User:
        """
        Authenticate a user. Returns a User object on success.
        Raises AuthenticationError on failure — never distinguishes
        "user not found" from "wrong password" to prevent enumeration.
        """
        if not username or not password:
            raise AuthenticationError("Username and password are required.")

        with get_connection() as conn:
            row = conn.execute(
                "SELECT * FROM users WHERE username = ? COLLATE NOCASE;",
                (username.strip(),),
            ).fetchone()

        if row is None:
            raise AuthenticationError("Invalid username or password.")

        if not row["is_active"]:
            raise AuthenticationError("This account has been deactivated.")

        # bcrypt.checkpw handles the salt stored inside the hash
        correct = bcrypt.checkpw(
            password.encode("utf-8"),
            row["password_hash"].encode("utf-8"),
        )
        if not correct:
            raise AuthenticationError("Invalid username or password.")

        return User(
            id=row["id"],
            username=row["username"],
            full_name=row["full_name"],
            role=row["role"],
            email=row["email"],
            is_active=bool(row["is_active"]),
            created_at=row["created_at"],
        )

    def change_password(self, user_id: int, old_password: str, new_password: str):
        """Let a user change their own password after verifying the old one."""
        self._validate_password_strength(new_password)

        with get_connection() as conn:
            row = conn.execute(
                "SELECT password_hash FROM users WHERE id = ?;", (user_id,)
            ).fetchone()
            if row is None:
                raise AuthenticationError("User not found.")
            if not bcrypt.checkpw(old_password.encode("utf-8"),
                                   row["password_hash"].encode("utf-8")):
                raise AuthenticationError("Old password is incorrect.")

            new_hash = bcrypt.hashpw(
                new_password.encode("utf-8"),
                bcrypt.gensalt(rounds=BCRYPT_ROUNDS),
            ).decode("utf-8")
            conn.execute(
                "UPDATE users SET password_hash = ? WHERE id = ?;",
                (new_hash, user_id),
            )

    @staticmethod
    def hash_password(plain: str) -> str:
        return bcrypt.hashpw(
            plain.encode("utf-8"),
            bcrypt.gensalt(rounds=BCRYPT_ROUNDS),
        ).decode("utf-8")

    @staticmethod
    def _validate_password_strength(password: str):
        if len(password) < 6:
            raise ValueError("Password must be at least 6 characters long.")
