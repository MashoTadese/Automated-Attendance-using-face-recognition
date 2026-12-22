"""
ui/take_attendance_frame.py
---------------------------
Take attendance page.
Camera stops IMMEDIATELY when Stop is clicked or page is left.
"""

import threading
import time
import cv2
import numpy as np
import customtkinter as ctk
from tkinter import messagebox
from datetime import datetime
from PIL import Image, ImageTk

from config.settings import (
    COLOR_PRIMARY, COLOR_SUCCESS, COLOR_DANGER, COLOR_CARD_BG,
    FONT_FAMILY, FONT_SIZE_H1, FONT_SIZE_H3, FONT_SIZE_BODY, FONT_SIZE_SMALL,
    CAMERA_INDEX, CAMERA_WIDTH, CAMERA_HEIGHT,
)
from services.attendance_service import AttendanceService
from services.student_service import StudentService
from services.course_service import CourseService
from face_recognition_module.pipeline_manager import pipeline_manager
from database.models import User

QUICK_SESSION_CODE = "QUICK-SESSION"
QUICK_SESSION_NAME = "Quick Attendance Session"


class TakeAttendanceFrame(ctk.CTkFrame):

    def __init__(self, parent, current_user: User, **kwargs):
        super().__init__(parent, fg_color="transparent", **kwargs)
        self.current_user = current_user
        self.att_svc      = AttendanceService()
        self.student_svc  = StudentService()
        self.course_svc   = CourseService()

        self._session_id  = None
        self._present_ids = set()
        self._photo       = None
        self._cap         = None

        # Single flag — set to True = STOP EVERYTHING NOW
        self._active = False

        self._build()

    # ── Page enter/leave ───────────────────────────────────────────────────

    def on_enter(self):
        pipeline_manager.start_loading(self._on_pipeline_ready)
        if pipeline_manager.ready:
            enrolled = pipeline_manager.enrolled_count()
            self._set_status(
                f"Ready — {enrolled} student(s) enrolled. "
                "Click ▶ Start Camera.", "success")
        elif pipeline_manager.loading:
            self._set_status(
                "Loading recognition model… you can start the camera now.",
                "info")

    def on_leave(self):
        """Called when navigating away — hard stop everything."""
        self._active = False
        # Do NOT sleep here — sleeping on UI thread freezes the app
        if self._cap:
            try:
                self._cap.release()
            except Exception:
                pass
            self._cap = None
        if self._session_id:
            try:
                self.att_svc.close_session(self._session_id)
            except Exception:
                pass
            self._session_id = None

    def _on_pipeline_ready(self, success, msg):
        level = "success" if success else "error"
        self.after(0, lambda: self._set_status(msg, level))

    # ── Layout ─────────────────────────────────────────────────────────────

    def _build(self):
        self.grid_columnconfigure(0, weight=1)
        self.grid_columnconfigure(1, weight=1)
        self.grid_rowconfigure(1, weight=1)

        hdr = ctk.CTkFrame(self, fg_color="transparent")
        hdr.grid(row=0, column=0, columnspan=2, sticky="ew", pady=(0, 12))
        ctk.CTkLabel(
            hdr, text="Take Attendance",
            font=(FONT_FAMILY, FONT_SIZE_H1, "bold"),
            text_color="#202124",
        ).pack(side="left")
        self._dt_label = ctk.CTkLabel(
            hdr, text="",
            font=(FONT_FAMILY, FONT_SIZE_BODY), text_color="#5f6368")
        self._dt_label.pack(side="right")
        self._tick_clock()

        # Left — present list
        left = ctk.CTkFrame(self, fg_color=COLOR_CARD_BG, corner_radius=12)
        left.grid(row=1, column=0, padx=(0, 8), sticky="nsew")
        left.grid_columnconfigure(0, weight=1)
        left.grid_rowconfigure(1, weight=1)

        list_hdr = ctk.CTkFrame(left, fg_color="transparent")
        list_hdr.grid(row=0, column=0, sticky="ew", padx=16, pady=(16, 4))
        ctk.CTkLabel(
            list_hdr, text="✅  Present Students",
            font=(FONT_FAMILY, FONT_SIZE_H3, "bold"),
            text_color="#202124",
        ).pack(side="left")
        self._count_label = ctk.CTkLabel(
            list_hdr, text="0",
            font=(FONT_FAMILY, 22, "bold"),
            text_color=COLOR_SUCCESS)
        self._count_label.pack(side="right")

        self._present_scroll = ctk.CTkScrollableFrame(
            left, fg_color="#f8f9fa", corner_radius=8)
        self._present_scroll.grid(
            row=1, column=0, sticky="nsew", padx=16, pady=(0, 16))

        # Right — camera
        right = ctk.CTkFrame(self, fg_color=COLOR_CARD_BG, corner_radius=12)
        right.grid(row=1, column=1, padx=(8, 0), sticky="nsew")
        right.grid_columnconfigure(0, weight=1)
        right.grid_rowconfigure(0, weight=1)

        self._cam_label = ctk.CTkLabel(
            right,
            text="Click  ▶ Start Camera  to begin",
            fg_color="#1a1a1a", corner_radius=8,
            font=(FONT_FAMILY, FONT_SIZE_BODY),
            text_color="#9aa0a6",
            width=CAMERA_WIDTH, height=CAMERA_HEIGHT)
        self._cam_label.grid(
            row=0, column=0, padx=16, pady=(16, 8), sticky="nsew")

        btn_row = ctk.CTkFrame(right, fg_color="transparent")
        btn_row.grid(row=1, column=0, sticky="ew", padx=16, pady=(0, 8))

        self._start_btn = ctk.CTkButton(
            btn_row, text="▶  Start Camera", height=42,
            fg_color=COLOR_SUCCESS, hover_color="#2d8a4e",
            font=(FONT_FAMILY, FONT_SIZE_BODY, "bold"),
            command=self._start)
        self._start_btn.pack(
            side="left", fill="x", expand=True, padx=(0, 8))

        self._stop_btn = ctk.CTkButton(
            btn_row, text="■  Stop", height=42, state="disabled",
            fg_color=COLOR_DANGER, hover_color="#c5392e",
            font=(FONT_FAMILY, FONT_SIZE_BODY, "bold"),
            command=self._stop)
        self._stop_btn.pack(side="left", fill="x", expand=True)

        ctk.CTkButton(
            right, text="🔄  New Session (clear list)", height=34,
            fg_color="#f1f3f4", text_color="#202124",
            hover_color="#e8eaed", border_width=1,
            border_color="#e0e0e0",
            font=(FONT_FAMILY, FONT_SIZE_SMALL),
            command=self._new_session,
        ).grid(row=2, column=0, sticky="ew", padx=16, pady=(0, 8))

        self._status_label = ctk.CTkLabel(
            right, text="",
            font=(FONT_FAMILY, FONT_SIZE_SMALL),
            text_color="#5f6368", wraplength=420)
        self._status_label.grid(
            row=3, column=0, padx=16, pady=(0, 16))

    # ── Hard stop — kills thread and releases camera IMMEDIATELY ───────────

    def _hard_stop(self):
        self._active = False
        if self._cap:
            try:
                self._cap.release()
            except Exception:
                pass
            self._cap = None
        if self._session_id:
            try:
                self.att_svc.close_session(self._session_id)
            except Exception:
                pass
            self._session_id = None

    # ── Session ────────────────────────────────────────────────────────────

    def _get_or_create_quick_course(self) -> int:
        courses = self.course_svc.list_courses()
        for c in courses:
            if c.course_code == QUICK_SESSION_CODE:
                return c.id
        return self.course_svc.create_course(
            course_code=QUICK_SESSION_CODE,
            course_name=QUICK_SESSION_NAME,
            department=None,
            lecturer_id=self.current_user.id,
        )

    def _open_new_session(self) -> int:
        course_id = self._get_or_create_quick_course()
        for s in self.att_svc.list_sessions(
                course_id=course_id, status="open"):
            self.att_svc.close_session(s.id)
        return self.att_svc.open_session(
            course_id, self.current_user.id)

    # ── Start / Stop ───────────────────────────────────────────────────────

    def _start(self):
        if pipeline_manager.ready and pipeline_manager.enrolled_count() == 0:
            messagebox.showwarning(
                "No Students Enrolled",
                "No students have face data yet.\n"
                "Go to Face Registration first.",
                parent=self)
            return

        if pipeline_manager.ready:
            # Refresh gallery in background — never block the UI thread
            threading.Thread(
                target=pipeline_manager.refresh_gallery,
                daemon=True).start()

        try:
            self._session_id  = self._open_new_session()
            self._present_ids = set()
        except Exception as e:
            messagebox.showerror("Session Error", str(e), parent=self)
            return

        # Set active BEFORE starting thread
        self._active = True
        self._start_btn.configure(state="disabled")
        self._stop_btn.configure(state="normal")

        if pipeline_manager.ready:
            self._set_status(
                "Camera running — point it at students…", "info")
        else:
            self._set_status(
                "Camera open — recognition starts when model loads…",
                "info")

        threading.Thread(
            target=self._camera_loop, daemon=True).start()

    def _stop(self):
        """Stop button — hard stop camera and close session."""
        self._hard_stop()
        self._start_btn.configure(state="normal")
        self._stop_btn.configure(state="disabled")
        self._cam_label.configure(
            image=None,
            text="Session stopped.\nClick ▶ Start Camera for a new session.",
            text_color="#9aa0a6")
        self._photo = None
        count = len(self._present_ids)
        self._set_status(
            f"✅ Session ended — {count} student(s) marked present.",
            "success")

    def _new_session(self):
        if self._active:
            messagebox.showwarning(
                "Camera Running",
                "Stop the camera first.", parent=self)
            return
        if self._session_id:
            self.att_svc.close_session(self._session_id)
            self._session_id = None
        self._present_ids = set()
        self._active = False
        for w in self._present_scroll.winfo_children():
            w.destroy()
        self._count_label.configure(text="0")
        self._cam_label.configure(
            image=None,
            text="Click  ▶ Start Camera  to begin",
            text_color="#9aa0a6")
        self._photo = None
        self._set_status(
            "New session ready. Click ▶ Start Camera.", "info")

    # ── Camera loop ────────────────────────────────────────────────────────

    def _camera_loop(self):
        from face_recognition_module.camera_manager import camera_manager

        # Wait for pre-opened camera (max 25s)
        for _ in range(50):
            if not self._active:
                return   # stopped before camera was ready
            if camera_manager.ready:
                break
            time.sleep(0.5)

        own_cap    = None
        use_manager = camera_manager.ready

        if not use_manager:
            own_cap = cv2.VideoCapture(CAMERA_INDEX, cv2.CAP_MSMF)
            own_cap.set(cv2.CAP_PROP_FRAME_WIDTH,  CAMERA_WIDTH)
            own_cap.set(cv2.CAP_PROP_FRAME_HEIGHT, CAMERA_HEIGHT)
            self._cap = own_cap
            if not own_cap.isOpened():
                self.after(0, lambda: self._set_status(
                    "Cannot open camera.", "error"))
                self._active = False
                self.after(0, lambda: self._start_btn.configure(
                    state="normal"))
                self.after(0, lambda: self._stop_btn.configure(
                    state="disabled"))
                return
            for _ in range(15):
                own_cap.read()
                time.sleep(0.05)

        frame_count   = 0
        frame_times   = []
        last_faces    = []
        recog_lock    = threading.Lock()
        recog_busy    = [False]

        def _recognise(f):
            try:
                result = pipeline_manager.pipeline.process_frame(f)
                with recog_lock:
                    last_faces.clear()
                    last_faces.extend(result)
            except Exception:
                pass
            finally:
                recog_busy[0] = False

        try:
            while self._active:   # ← single flag, checked every frame
                # Read frame
                if use_manager:
                    frame = camera_manager.read()
                    if frame is None:
                        time.sleep(0.01)
                        continue
                else:
                    ret, frame = own_cap.read()
                    if not ret or frame is None:
                        time.sleep(0.01)
                        continue

                frame_count += 1
                frame_times.append(time.time())
                if len(frame_times) > 30:
                    frame_times = frame_times[-30:]

                # Background recognition every 4th frame
                if (pipeline_manager.ready
                        and frame_count % 4 == 0
                        and not recog_busy[0]):
                    recog_busy[0] = True
                    threading.Thread(
                        target=_recognise,
                        args=(frame.copy(),),
                        daemon=True).start()

                # Draw
                display = frame.copy()
                if not pipeline_manager.ready:
                    cv2.putText(
                        display, "Loading model...",
                        (20, 36), cv2.FONT_HERSHEY_SIMPLEX,
                        0.7, (255, 165, 0), 2, cv2.LINE_AA)
                else:
                    with recog_lock:
                        faces = list(last_faces)

                    for pf in faces:
                        x1, y1, x2, y2 = pf.bbox
                        if pf.recognition.matched:
                            color = (34, 168, 83)
                            label = pf.student_name
                            sid   = pf.recognition.student_id
                            if sid and sid not in self._present_ids:
                                ok, _ = self.att_svc.record_attendance(
                                    self._session_id, sid,
                                    pf.recognition.confidence)
                                if ok:
                                    self._present_ids.add(sid)
                                    n = pf.student_name
                                    c = pf.student_code
                                    cf = pf.recognition.confidence
                                    self.after(0,
                                        lambda n=n, c=c, cf=cf:
                                            self._add_row(n, c, cf))
                        else:
                            color = (60, 100, 220)
                            label = "Unknown"

                        cv2.rectangle(
                            display, (x1, y1), (x2, y2), color, 2)
                        text = (f"{label}  "
                                f"{pf.recognition.best_similarity:.0%}")
                        (tw, th), _ = cv2.getTextSize(
                            text, cv2.FONT_HERSHEY_SIMPLEX, 0.55, 1)
                        py1 = max(y1 - th - 10, 0)
                        cv2.rectangle(
                            display, (x1, py1),
                            (x1 + tw + 10, y1), color, -1)
                        cv2.putText(
                            display, text, (x1 + 5, y1 - 4),
                            cv2.FONT_HERSHEY_SIMPLEX, 0.55,
                            (255, 255, 255), 1, cv2.LINE_AA)

                    if not faces:
                        cv2.putText(
                            display, "No face detected",
                            (20, 36), cv2.FONT_HERSHEY_SIMPLEX,
                            0.7, (80, 80, 80), 2, cv2.LINE_AA)

                # FPS
                if len(frame_times) > 1:
                    fps = (len(frame_times) - 1) / (
                        frame_times[-1] - frame_times[0])
                    cv2.putText(
                        display, f"FPS: {fps:.0f}",
                        (CAMERA_WIDTH - 90, CAMERA_HEIGHT - 12),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.55,
                        (200, 200, 200), 1, cv2.LINE_AA)

                # Push to UI
                rgb   = cv2.cvtColor(display, cv2.COLOR_BGR2RGB)
                w     = self._cam_label.winfo_width()
                h     = self._cam_label.winfo_height()
                if w < 10 or h < 10:
                    w, h = CAMERA_WIDTH, CAMERA_HEIGHT
                img   = Image.fromarray(rgb).resize((w, h))
                photo = ImageTk.PhotoImage(img)

                def _ui(p=photo):
                    try:
                        self._cam_label.configure(image=p, text="")
                        self._photo = p
                    except Exception:
                        pass

                self.after(0, _ui)
                time.sleep(0.01)

        finally:
            if own_cap:
                try:
                    own_cap.release()
                except Exception:
                    pass
            self._cap = None
            self.after(0, lambda: self._start_btn.configure(state="normal"))
            self.after(0, lambda: self._stop_btn.configure(state="disabled"))

    # ── Present list ───────────────────────────────────────────────────────

    def _add_row(self, name, code, conf):
        now = datetime.now().strftime("%H:%M:%S")
        row = ctk.CTkFrame(
            self._present_scroll,
            fg_color="#e6f4ea", corner_radius=8, height=52)
        row.pack(fill="x", pady=3)
        row.pack_propagate(False)
        ctk.CTkLabel(
            row, text=f"✅  {name}",
            font=(FONT_FAMILY, FONT_SIZE_BODY, "bold"),
            text_color="#202124", anchor="w",
        ).place(x=10, y=6)
        ctk.CTkLabel(
            row,
            text=f"{code}  •  {conf:.0%}  •  {now}",
            font=(FONT_FAMILY, 10),
            text_color="#5f6368", anchor="w",
        ).place(x=10, y=28)
        count = len(self._present_scroll.winfo_children())
        self._count_label.configure(text=str(count))

    # ── Helpers ────────────────────────────────────────────────────────────

    def _set_status(self, msg, level="info"):
        colors = {
            "info":    "#5f6368",
            "success": "#34a853",
            "error":   "#ea4335",
        }
        self._status_label.configure(
            text=msg,
            text_color=colors.get(level, "#5f6368"))

    def _tick_clock(self):
        self._dt_label.configure(
            text=datetime.now().strftime(
                "%A, %d %B %Y   %H:%M:%S"))
        self.after(1000, self._tick_clock)
