"""
ui/face_registration_frame.py
-----------------------------
Face enrollment — captures face samples for a student.

Design:
  - Uses pre-opened camera_manager (no open delay)
  - Runs insightface detection once per frame in background thread
  - Display thread never blocks
  - Auto-captures samples every 1.5 seconds when face is detected
"""

import threading
import time
import cv2
import numpy as np
import customtkinter as ctk
from tkinter import messagebox
from PIL import Image, ImageTk

from config.settings import (
    COLOR_PRIMARY, COLOR_SUCCESS, COLOR_DANGER,
    COLOR_CARD_BG, COLOR_BORDER,
    FONT_FAMILY, FONT_SIZE_H1, FONT_SIZE_H3,
    FONT_SIZE_BODY, FONT_SIZE_SMALL,
    CAMERA_INDEX, CAMERA_WIDTH, CAMERA_HEIGHT,
    ENROLLMENT_SAMPLE_COUNT,
    INSIGHTFACE_ROOT, INSIGHTFACE_MODEL, FACE_DET_SIZE,
)
from services.student_service import StudentService
from face_recognition_module.encoder import FaceEncoder
from face_recognition_module.pipeline_manager import pipeline_manager
from database.models import User


class FaceRegistrationFrame(ctk.CTkFrame):

    def __init__(self, parent, current_user: User, **kwargs):
        super().__init__(parent, fg_color="transparent", **kwargs)
        self.current_user         = current_user
        self.svc                  = StudentService()
        self._selected_student_id = None
        self._selected_name       = ""
        self._running             = False
        self._saving              = False
        self._samples: list       = []
        self._photo               = None

        # Detection result shared between threads
        self._det_result  = []     # list of insightface face objects
        self._det_lock    = threading.Lock()
        self._det_busy    = False  # True while detection is running
        self._active      = False  # single stop flag

        self._build()

    def on_enter(self):
        self._refresh_student_list()
        pipeline_manager.start_loading(self._on_model_ready)
        if pipeline_manager.ready:
            self._set_status(
                "Model ready. Select a student then click ▶ Start Camera.",
                "success")
        else:
            self._set_status(
                "Loading model in background — camera will work immediately.",
                "info")

    def on_leave(self):
        # Hard stop — no sleep on UI thread
        self._active  = False
        self._running = False

    def _on_model_ready(self, success: bool, msg: str):
        level = "success" if success else "error"
        self.after(0, lambda: self._set_status(msg, level))

    # ── Layout ─────────────────────────────────────────────────────────────

    def _build(self):
        self.grid_columnconfigure(0, weight=1)
        self.grid_columnconfigure(1, weight=1)
        self.grid_rowconfigure(1, weight=1)

        # Header
        hdr = ctk.CTkFrame(self, fg_color="transparent")
        hdr.grid(row=0, column=0, columnspan=2, sticky="ew", pady=(0, 12))
        ctk.CTkLabel(
            hdr, text="Face Registration",
            font=(FONT_FAMILY, FONT_SIZE_H1, "bold"),
            text_color="#202124",
        ).pack(side="left")
        ctk.CTkLabel(
            hdr,
            text=f"Auto-captures {ENROLLMENT_SAMPLE_COUNT} face samples.",
            font=(FONT_FAMILY, FONT_SIZE_SMALL), text_color="#5f6368",
        ).pack(side="left", padx=12)

        # ── Left: student list ───────────────────────────────────────────
        left = ctk.CTkFrame(self, fg_color=COLOR_CARD_BG, corner_radius=12)
        left.grid(row=1, column=0, padx=(0, 8), sticky="nsew")
        left.grid_rowconfigure(2, weight=1)
        left.grid_columnconfigure(0, weight=1)

        ctk.CTkLabel(
            left, text="Select Student",
            font=(FONT_FAMILY, FONT_SIZE_H3, "bold"),
        ).grid(row=0, column=0, sticky="w", padx=16, pady=(16, 4))

        self._search_var = ctk.StringVar()
        self._search_var.trace_add(
            "write", lambda *_: self._refresh_student_list())
        ctk.CTkEntry(
            left, textvariable=self._search_var,
            placeholder_text="🔍 Search students…",
            height=36, corner_radius=8,
            font=(FONT_FAMILY, FONT_SIZE_BODY),
        ).grid(row=1, column=0, sticky="ew", padx=16, pady=(0, 8))

        self._student_listbox = ctk.CTkScrollableFrame(
            left, fg_color="#f8f9fa", corner_radius=8)
        self._student_listbox.grid(
            row=2, column=0, sticky="nsew", padx=16, pady=(0, 8))

        self._sel_label = ctk.CTkLabel(
            left, text="No student selected",
            font=(FONT_FAMILY, FONT_SIZE_SMALL),
            text_color="#5f6368", wraplength=200)
        self._sel_label.grid(row=3, column=0, padx=16, pady=(0, 16))

        # ── Right: camera ────────────────────────────────────────────────
        right = ctk.CTkFrame(self, fg_color=COLOR_CARD_BG, corner_radius=12)
        right.grid(row=1, column=1, padx=(8, 0), sticky="nsew")
        right.grid_columnconfigure(0, weight=1)
        right.grid_rowconfigure(1, weight=1)

        ctk.CTkLabel(
            right, text="Camera Preview",
            font=(FONT_FAMILY, FONT_SIZE_H3, "bold"),
        ).grid(row=0, column=0, sticky="w", padx=16, pady=(16, 4))

        self._cam_label = ctk.CTkLabel(
            right,
            text="Select a student, then press\n▶ Start Camera",
            fg_color="#1a1a1a", corner_radius=8,
            font=(FONT_FAMILY, FONT_SIZE_BODY),
            text_color="#9aa0a6",
        )
        self._cam_label.grid(
            row=1, column=0, padx=16, pady=(0, 8), sticky="nsew")

        # Progress
        prog = ctk.CTkFrame(right, fg_color="transparent")
        prog.grid(row=2, column=0, sticky="ew", padx=16, pady=(0, 4))
        prog.grid_columnconfigure(1, weight=1)

        self._progress_label = ctk.CTkLabel(
            prog,
            text=f"Samples: 0 / {ENROLLMENT_SAMPLE_COUNT}",
            font=(FONT_FAMILY, FONT_SIZE_SMALL, "bold"),
            width=140, anchor="w")
        self._progress_label.grid(row=0, column=0, sticky="w")

        self._progress_bar = ctk.CTkProgressBar(prog, height=14)
        self._progress_bar.set(0)
        self._progress_bar.grid(
            row=0, column=1, sticky="ew", padx=(8, 0))

        self._countdown_label = ctk.CTkLabel(
            right, text="",
            font=(FONT_FAMILY, FONT_SIZE_SMALL),
            text_color=COLOR_PRIMARY)
        self._countdown_label.grid(
            row=3, column=0, padx=16, pady=(0, 2))

        self._status_label = ctk.CTkLabel(
            right,
            text="Select a student from the left panel, then start the camera.",
            font=(FONT_FAMILY, FONT_SIZE_SMALL),
            text_color="#5f6368", wraplength=380)
        self._status_label.grid(
            row=4, column=0, padx=16, pady=(0, 8))

        btns = ctk.CTkFrame(right, fg_color="transparent")
        btns.grid(row=5, column=0, padx=16, pady=(0, 16), sticky="ew")

        self._start_btn = ctk.CTkButton(
            btns, text="▶  Start Camera", height=42,
            fg_color=COLOR_SUCCESS, hover_color="#2d8a4e",
            font=(FONT_FAMILY, FONT_SIZE_BODY, "bold"),
            command=self._start_capture)
        self._start_btn.pack(
            side="left", fill="x", expand=True, padx=(0, 8))

        self._stop_btn = ctk.CTkButton(
            btns, text="■  Stop", height=42, state="disabled",
            fg_color=COLOR_DANGER, hover_color="#c5392e",
            font=(FONT_FAMILY, FONT_SIZE_BODY),
            command=self._stop_camera)
        self._stop_btn.pack(side="left", fill="x", expand=True)

    # ── Student list ───────────────────────────────────────────────────────

    def _refresh_student_list(self, *_):
        for w in self._student_listbox.winfo_children():
            w.destroy()
        q = self._search_var.get().strip()
        students = self.svc.list_students(search=q)
        if not students:
            ctk.CTkLabel(
                self._student_listbox,
                text="No students yet.\nAdd students first.",
                font=(FONT_FAMILY, FONT_SIZE_SMALL),
                text_color="#9aa0a6",
            ).pack(pady=12)
            return
        for s in students:
            tag = "✅" if s.has_embedding else "⚠️ "
            ctk.CTkButton(
                self._student_listbox,
                text=f"{tag} {s.full_name}  ({s.student_id})",
                anchor="w", height=36, corner_radius=6,
                fg_color="transparent", text_color="#202124",
                hover_color="#e8eaed",
                font=(FONT_FAMILY, FONT_SIZE_SMALL),
                command=lambda sid=s.id, sn=s.full_name, sc=s.student_id:
                    self._select_student(sid, sn, sc),
            ).pack(fill="x", pady=2)

    def _select_student(self, student_id: int, name: str, code: str):
        self._selected_student_id = student_id
        self._selected_name       = name
        self._sel_label.configure(
            text=f"✔  {name}\n({code})",
            text_color=COLOR_PRIMARY)
        self._samples  = []
        self._saving   = False
        self._update_progress(0)
        self._countdown_label.configure(text="")
        self._set_status(
            f"Ready. Click ▶ Start Camera to capture "
            f"{ENROLLMENT_SAMPLE_COUNT} samples.", "info")

    # ── Start / Stop ───────────────────────────────────────────────────────

    def _start_capture(self):
        if self._selected_student_id is None:
            messagebox.showwarning(
                "No Student Selected",
                "Please click on a student name in the left list first.",
                parent=self)
            return

        self._samples  = []
        self._saving   = False
        self._running  = True
        self._active   = True
        self._update_progress(0)
        self._countdown_label.configure(text="")
        self._start_btn.configure(state="disabled")
        self._stop_btn.configure(state="normal")

        with self._det_lock:
            self._det_result = []
        self._det_busy = False

        self._set_status(
            "Camera open — look at the camera. Samples capture automatically.",
            "info")

        threading.Thread(target=self._camera_loop, daemon=True).start()

    def _stop_camera(self):
        self._active  = False
        self._running = False
        self._start_btn.configure(state="normal")
        self._stop_btn.configure(state="disabled")
        self._cam_label.configure(
            image=None,
            text="Camera stopped.\nClick ▶ Start Camera to try again.",
            text_color="#9aa0a6")
        self._photo = None
        self._countdown_label.configure(text="")

    # ── Camera loop ────────────────────────────────────────────────────────

    def _camera_loop(self):
        """
        Main camera loop — runs in a background thread.
        Uses camera_manager (pre-opened at startup) for instant frames.
        Runs face detection every 3rd frame in its own thread.
        """
        from face_recognition_module.camera_manager import camera_manager

        # Wait up to 25s for pre-opened camera
        for _ in range(50):
            if camera_manager.ready:
                break
            time.sleep(0.5)

        # If still not ready, open our own camera
        own_cap = None
        if not camera_manager.ready:
            own_cap = cv2.VideoCapture(CAMERA_INDEX, cv2.CAP_MSMF)
            own_cap.set(cv2.CAP_PROP_FRAME_WIDTH,  CAMERA_WIDTH)
            own_cap.set(cv2.CAP_PROP_FRAME_HEIGHT, CAMERA_HEIGHT)
            if not own_cap.isOpened():
                self.after(0, lambda: self._set_status(
                    "Cannot open camera. Check webcam connection.", "error"))
                self._running = False
                self.after(0, lambda: self._start_btn.configure(state="normal"))
                self.after(0, lambda: self._stop_btn.configure(state="disabled"))
                return
            # Discard first frames
            for _ in range(15):
                own_cap.read()
                time.sleep(0.05)

        frame_count  = 0
        last_capture = 0.0
        interval     = 1.5

        def _run_detection(f):
            """Detect faces in background — stores result in _det_result."""
            try:
                if not pipeline_manager.ready:
                    return
                app = pipeline_manager.pipeline._app
                faces = app.get(f)
                with self._det_lock:
                    self._det_result = faces
            except Exception:
                pass
            finally:
                self._det_busy = False

        try:
            while self._running and self._active:
                # Read frame
                if own_cap:
                    ret, frame = own_cap.read()
                    if not ret or frame is None:
                        time.sleep(0.01)
                        continue
                else:
                    frame = camera_manager.read()
                    if frame is None:
                        time.sleep(0.01)
                        continue

                frame_count += 1
                now = time.time()

                # Fire detection every 3rd frame (non-blocking)
                if (pipeline_manager.ready
                        and frame_count % 3 == 0
                        and not self._det_busy
                        and not self._saving):
                    self._det_busy = True
                    threading.Thread(
                        target=_run_detection,
                        args=(frame.copy(),),
                        daemon=True,
                    ).start()

                # Build display frame
                display = frame.copy()

                if not pipeline_manager.ready:
                    cv2.putText(
                        display, "Loading model...",
                        (20, 36), cv2.FONT_HERSHEY_SIMPLEX,
                        0.7, (255, 165, 0), 2, cv2.LINE_AA)
                else:
                    with self._det_lock:
                        faces = list(self._det_result)

                    face_found = len(faces) > 0

                    for face in faces:
                        x1, y1, x2, y2 = [int(v) for v in face.bbox]
                        n = len(self._samples)
                        color = ((255, 165, 0) if self._saving or
                                 n >= ENROLLMENT_SAMPLE_COUNT
                                 else (34, 168, 83))
                        cv2.rectangle(display, (x1, y1), (x2, y2), color, 2)
                        label = (f"Sample {n}/{ENROLLMENT_SAMPLE_COUNT}"
                                 if n < ENROLLMENT_SAMPLE_COUNT
                                 else "✓ Done")
                        cv2.putText(
                            display, label,
                            (x1, max(y1 - 8, 14)),
                            cv2.FONT_HERSHEY_SIMPLEX,
                            0.6, color, 2, cv2.LINE_AA)

                    # Auto-capture a sample
                    if (not self._saving
                            and face_found
                            and len(self._samples) < ENROLLMENT_SAMPLE_COUNT
                            and now - last_capture > interval):
                        best = max(faces,
                                   key=lambda f: float(f.det_score),
                                   default=None)
                        if best and float(best.det_score) > 0.65:
                            emb = best.normed_embedding
                            if emb is not None:
                                self._samples.append(
                                    np.asarray(emb, dtype=np.float32))
                                last_capture = now
                                count = len(self._samples)
                                remaining = ENROLLMENT_SAMPLE_COUNT - count

                                self.after(0, lambda c=count:
                                           self._update_progress(c))
                                if remaining > 0:
                                    self.after(0, lambda r=remaining:
                                               self._countdown_label.configure(
                                                   text=f"{r} more needed"))
                                else:
                                    self._saving = True
                                    self.after(0, lambda:
                                               self._countdown_label.configure(
                                                   text="✅ All samples captured!"))
                                    self.after(400, self._save_embeddings)

                    if not face_found:
                        cv2.putText(
                            display, "No face — move closer",
                            (20, 36), cv2.FONT_HERSHEY_SIMPLEX,
                            0.65, (60, 100, 220), 2, cv2.LINE_AA)

                # Push frame to UI
                try:
                    rgb = cv2.cvtColor(display, cv2.COLOR_BGR2RGB)
                    w   = self._cam_label.winfo_width()
                    h   = self._cam_label.winfo_height()
                    if w < 10 or h < 10:
                        w, h = CAMERA_WIDTH, CAMERA_HEIGHT
                    pil   = Image.fromarray(rgb).resize((w, h))
                    photo = ImageTk.PhotoImage(pil)

                    def _ui(p=photo):
                        try:
                            self._cam_label.configure(image=p, text="")
                            self._photo = p
                        except Exception:
                            pass

                    self.after(0, _ui)
                except Exception:
                    pass

                time.sleep(0.03)   # ~30 FPS

        finally:
            if own_cap:
                try:
                    own_cap.release()
                except Exception:
                    pass
            self._active  = False
            self._running = False
            self.after(0, lambda: self._start_btn.configure(state="normal"))
            self.after(0, lambda: self._stop_btn.configure(state="disabled"))

    # ── Save embeddings ────────────────────────────────────────────────────

    def _save_embeddings(self):
        self._running = False

        if not self._samples:
            self._set_status("No samples collected — try again.", "error")
            self._saving = False
            return

        try:
            FaceEncoder.delete_embeddings_for_student(
                self._selected_student_id)
            FaceEncoder.save_many(
                self._selected_student_id, self._samples)
            count = len(self._samples)
            # Refresh shared gallery in background
            threading.Thread(
                target=pipeline_manager.refresh_gallery,
                daemon=True).start()

            self._set_status(
                f"✅ {count} samples saved! "
                f"{self._selected_name} can now be recognized.",
                "success")
            messagebox.showinfo(
                "Registration Complete",
                f"{count} face samples saved for {self._selected_name}.\n\n"
                "They will now be recognized during attendance.",
                parent=self)
            self._refresh_student_list()
            self._update_progress(count)

        except Exception as e:
            self._set_status(f"Save error: {e}", "error")
            messagebox.showerror("Save Error", str(e), parent=self)
        finally:
            self._saving = False
            self._start_btn.configure(state="normal")
            self._stop_btn.configure(state="disabled")

    # ── Helpers ────────────────────────────────────────────────────────────

    def _update_progress(self, count: int):
        self._progress_label.configure(
            text=f"Samples: {count} / {ENROLLMENT_SAMPLE_COUNT}")
        self._progress_bar.set(count / max(ENROLLMENT_SAMPLE_COUNT, 1))

    def _set_status(self, msg: str, level: str = "info"):
        colors = {
            "info":    "#5f6368",
            "success": "#34a853",
            "error":   "#ea4335",
        }
        self._status_label.configure(
            text=msg, text_color=colors.get(level, "#5f6368"))
