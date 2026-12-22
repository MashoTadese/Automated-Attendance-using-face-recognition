"""
tests/manage_admin.py
---------------------
Manually create or reset admin credentials.
Run: python tests/manage_admin.py
"""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import bcrypt
from database.connection import get_connection

print("\n=== ADMIN ACCOUNT MANAGER ===\n")

# Show current users
with get_connection() as conn:
    users = conn.execute(
        "SELECT id, username, full_name, role, is_active FROM users ORDER BY role"
    ).fetchall()
    print("Current users:")
    print(f"  {'ID':<5} {'Username':<20} {'Full Name':<25} {'Role':<10} Active")
    print("  " + "-"*70)
    for u in users:
        status = "YES" if u["is_active"] else "NO"
        print(f"  {u['id']:<5} {u['username']:<20} {u['full_name']:<25} "
              f"{u['role']:<10} {status}")

print()
print("Options:")
print("  1. Create new admin user")
print("  2. Reset password for existing user")
print("  3. Exit")
print()

choice = input("Enter choice (1/2/3): ").strip()

if choice == "1":
    print()
    username  = input("Enter new username : ").strip()
    full_name = input("Enter full name    : ").strip()
    password  = input("Enter password     : ").strip()

    if not username or not full_name or not password:
        print("ERROR: All fields are required.")
        sys.exit(1)

    if len(password) < 6:
        print("ERROR: Password must be at least 6 characters.")
        sys.exit(1)

    pw_hash = bcrypt.hashpw(
        password.encode("utf-8"),
        bcrypt.gensalt(rounds=12)
    ).decode("utf-8")

    try:
        with get_connection() as conn:
            # Check if username already exists
            exists = conn.execute(
                "SELECT 1 FROM users WHERE username = ? COLLATE NOCASE",
                (username,)
            ).fetchone()
            if exists:
                print(f"ERROR: Username '{username}' already exists.")
                sys.exit(1)
            conn.execute(
                "INSERT INTO users (username, password_hash, full_name, role) "
                "VALUES (?, ?, ?, 'admin')",
                (username, pw_hash, full_name)
            )
        print(f"\nSUCCESS: Admin '{username}' created.")
        print(f"  Username : {username}")
        print(f"  Password : {password}")
        print(f"  Role     : admin")

    except Exception as e:
        print(f"ERROR: {e}")

elif choice == "2":
    print()
    username = input("Enter username to reset: ").strip()
    new_pass = input("Enter new password     : ").strip()

    if not username or not new_pass:
        print("ERROR: Both fields are required.")
        sys.exit(1)

    if len(new_pass) < 6:
        print("ERROR: Password must be at least 6 characters.")
        sys.exit(1)

    pw_hash = bcrypt.hashpw(
        new_pass.encode("utf-8"),
        bcrypt.gensalt(rounds=12)
    ).decode("utf-8")

    with get_connection() as conn:
        user = conn.execute(
            "SELECT id, full_name FROM users WHERE username = ? COLLATE NOCASE",
            (username,)
        ).fetchone()
        if user is None:
            print(f"ERROR: Username '{username}' not found.")
            sys.exit(1)
        conn.execute(
            "UPDATE users SET password_hash = ? WHERE id = ?",
            (pw_hash, user["id"])
        )

    print(f"\nSUCCESS: Password reset for '{username}' ({user['full_name']}).")
    print(f"  New password : {new_pass}")

elif choice == "3":
    print("Exited.")
else:
    print("Invalid choice.")
