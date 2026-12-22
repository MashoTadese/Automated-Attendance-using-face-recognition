"""
main.py
-------
Application entry point.

Responsibilities:
  1. Run database migrations (create tables, seed admin user).
  2. Show the login window.
  3. On successful login, destroy the login window and open the main app.
  4. On logout, destroy the main app and show login again.
"""

import sys
import os

# Make sure all our package directories are on the Python path
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
if BASE_DIR not in sys.path:
    sys.path.insert(0, BASE_DIR)

import customtkinter as ctk
from database.migrations import run_migrations
from ui.login_window import LoginWindow
from ui.app import MainApp
from database.models import User


def main():
    ctk.set_appearance_mode("light")
    ctk.set_default_color_theme("blue")

    # Ensure database tables exist before anything else touches them.
    try:
        run_migrations()
    except Exception as e:
        import tkinter.messagebox as mb
        mb.showerror("Database Error",
                     f"Could not initialise the database:\n{e}\n\n"
                     "Check that the database/ folder is writable.")
        sys.exit(1)

    # Start loading the face recognition model immediately in the background
    # so it is ready by the time the user navigates to any camera page.
    from face_recognition_module.pipeline_manager import pipeline_manager
    pipeline_manager.start_loading()

    # Also open the camera immediately so it is ready when needed.
    # cv2.VideoCapture can take 25+ seconds on Windows — doing it now
    # means the user never waits when they click Start Camera.
    from face_recognition_module.camera_manager import camera_manager
    camera_manager.start()

    # We use a mutable container so the callbacks can reassign the window.
    state: dict = {"login": None, "app": None}

    def on_login(user: User):
        """Destroy the login window; open the main application."""
        if state["login"]:
            state["login"].destroy()
            state["login"] = None
        app = MainApp(current_user=user, on_logout=on_logout)
        state["app"] = app
        app.mainloop()

    def on_logout():
        """Destroy the main application; go back to the login window."""
        if state["app"]:
            state["app"].destroy()
            state["app"] = None
        show_login()

    def show_login():
        login = LoginWindow(on_login_success=on_login)
        state["login"] = login
        login.mainloop()

    show_login()


if __name__ == "__main__":
    main()
