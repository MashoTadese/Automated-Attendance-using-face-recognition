"""
ui/face_recognition_frame.py
---------------------------
Standalone live recognition page (no attendance recording).

Purpose: demonstrate the recognition pipeline on its own —
  - live camera with bounding boxes and labels
  - recognized students listed with confidence
  - enrolled-student gallery shown so the user knows
    exactly who the system can currently identify
"""

import threading
import time
import cv2
import numpy as np
import customtkinter as ctk

from config.settings import (
    COLOR_PRIMARY, COLOR_SUCCESS, COLOR_DANGER, COLOR_CARD_BG,
    FONT_FAMILY, FONT_SIZE_H1, FONT_SIZE_H3, FONT_SIZE_BODY, FONT_SIZE_SMALL,
    CAMERA_INDEX, CAMERA_WIDTH, CAMERA_HEIGHT,
)
from services.student_service import StudentService
from face_recognition_module.pipeline_manager import pipeline_manager
from database.models import User


class FaceRecognitionFrame(ctk.CTkFrame):

    def __init__(self, parent, current_user: User, **kwargs):
        super().__init__(parent, fg_color="transparent", **kwargs)
        self.current_user = current_user
        self.student_svc = StudentService()

        self._pipeline = None
        self._pipeline_ready = False
        self._cap = None
        self._active = False   # single stop flag — set False to kill thread
        self._photo = None
        self._seen_ids = set()
        self._build()

    def on_enter(self):
        self._refresh_gallery()
        pipeline_manager.start_loading(self._on_pipeline_ready)
        if pipeline_manager.ready:
            enrolled = pipeline_manager.enrolled_count()
            self._set_status(
                f"Model ready — {enrolled} enrolled student(s) in the gallery.",
                "success"
            )
        elif pipeline_manager.loading:
            self._set_status("Loading recognition model… please wait.", "info")

    def on_leave(self):
        # Hard stop — no sleep on UI thread
        self._active = False

    # ── Layout ─────────────────────────────────────────────────────────────

    def _build(self):
        self.grid_columnconfigure(0, weight=1)
        self.grid_columnconfigure(1, weight=1)
        self.grid_rowconfigure(1, weight=1)

        hdr = ctk.CTkFrame(self, fg_color="transparent")
        hdr.grid(row=0, column=0, columnspan=2, sticky="ew", pady=(0, 12))
        ctk.CTkLabel(
            hdr, text="Face Recognition",
            font=(FONT_FAMILY, FONT_SIZE_H1, "bold"), text_color="#202124",
        ).pack(side="left")
        ctk.CTkLabel(
            hdr, text="Live recognition — no attendance is recorded here.",
            font=(FONT_FAMILY, FONT_SIZE_BODY), text_color="#5f6368",
        ).pack(side="left", padx=16)

        # ── Left: enrolled students gallery ─────────────────────────────
        left = ctk.CTkFrame(self, fg_color=COLOR_CARD_BG, corner_radius=12)
        left.grid(row=1, column=0, padx=(0, 8), sticky="nsew")
        left.grid_columnconfigure(0, weight=1)
        left.grid_rowconfigure(1, weight=1)

        ctk.CTkLabel(
            left, text="Enrolled Students",
            font=(FONT_FAMILY, FONT_SIZE_H3, "bold"),
        ).grid(row=0, column=0, sticky="w", padx=16, pady=(16, 4))

        self._gallery = ctk.CTkScrollableFrame(
            left, fg_color="#f8f9fa", corner_radius=8,
        )
        self._gallery.grid(row=1, column=0, sticky="nsew", padx=16, pady=(0, 8))

        self._gallery_count = ctk.CTkLabel(
            left, text="", font=(FONT_FAMILY, FONT_SIZE_SMALL),
            text_color="#5f6368",
        )
        self._gallery_count.grid(row=2, column=0, padx=16, pady=(0, 16))

        # ── Right: camera + recognized list ─────────────────────────────
        right = ctk.CTkFrame(self, fg_color=COLOR_CARD_BG, corner_radius=12)
        right.grid(row=1, column=1, padx=(8, 0), sticky="nsew")
        right.grid_columnconfigure(0, weight=1)
        right.grid_rowconfigure(0, weight=1)
        right.grid_rowconfigure(2, weight=0)

        self._cam_label = ctk.CTkLabel(
            right, text="Press Start Camera",
            fg_color="#1a1a1a", corner_radius=8,
            font=(FONT_FAMILY, FONT_SIZE_BODY), text_color="#9aa0a6",
            width=CAMERA_WIDTH, height=CAMERA_HEIGHT,
        )
        self._cam_label.grid(row=0, column=0, padx=16, pady=(16, 4), sticky="nsew")

        # Camera controls
        cam_btns = ctk.CTkFrame(right, fg_color="transparent")
        cam_btns.grid(row=1, column=0, sticky="ew", padx=16, pady=(0, 4))

        self._start_btn = ctk.CTkButton(
            cam_btns, text="▶ Start Camera", height=36,
            fg_color=COLOR_SUCCESS, hover_color="#2d8a4e",
            font=(FONT_FAMILY, FONT_SIZE_BODY, "bold"),
            command=self._start_camera,
        )
        self._start_btn.pack(side="left", fill="x", expand=True, padx=(0, 8))

        self._stop_btn = ctk.CTkButton(
            cam_btns, text="■ Stop", height=36, state="disabled",
            fg_color=COLOR_DANGER, hover_color="#c5392e",
            font=(FONT_FAMILY, FONT_SIZE_BODY),
            command=self._stop_camera,
        )
        self._stop_btn.pack(side="left", fill="x", expand=True)

        # Recognized list
        ctk.CTkLabel(
            right, text="Recognized This Session",
            font=(FONT_FAMILY, FONT_SIZE_H3, "bold"),
        ).grid(row=2, column=0, sticky="w", padx=16, pady=(8, 4))

        self._recog_scroll = ctk.CTkScrollableFrame(
            right, fg_color="#f8f9fa", corner_radius=8, height=150,
        )
        self._recog_scroll.grid(row=3, column=0, sticky="ew", padx=16, pady=(0, 4))
        right.grid_rowconfigure(3, weight=0, minsize=150)

        self._status_label = ctk.CTkLabel(
            right, text="Model loading…",
            font=(FONT_FAMILY, FONT_SIZE_SMALL), text_color="#5f6368",
            wraplength=400,
        )
        self._status_label.grid(row=4, column=0, padx=16, pady=(0, 16))

    # ── Gallery ────────────────────────────────────────────────────────────

    def _refresh_gallery(self):
        for w in self._gallery.winfo_children():
            w.destroy()
        students = self.student_svc.list_students()
        enrolled = 0
        for s in students:
            if s.has_embedding:
                enrolled += 1
                row = ctk.CTkFrame(
                    self._gallery, fg_color="#e6f4ea", corner_radius=6, height=42,
                )
                row.pack(fill="x", pady=2)
                row.pack_propagate(False)
                ctk.CTkLabel(
                    row, text=f"✅ {s.full_name}", anchor="w",
                    font=(FONT_FAMILY, FONT_SIZE_SMALL, "bold"),
                ).pack(side="left", padx=8)
                ctk.CTkLabel(
                    row, text=s.student_id, anchor="e", text_color="#5f6368",
                    font=(FONT_FAMILY, 10),
                ).pack(side="right", padx=8)
            else:
                row = ctk.CTkFrame(
                    self._gallery, fg_color="#fef7e0", corner_radius=6, height=42,
                )
                row.pack(fill="x", pady=2)
                row.pack_propagate(False)
                ctk.CTkLabel(
                    row, text=f"⚠️ {s.full_name} — no face data", anchor="w",
                    font=(FONT_FAMILY, FONT_SIZE_SMALL),
                ).pack(side="left", padx=8)
                ctk.CTkLabel(
                    row, text=s.student_id, anchor="e", text_color="#5f6368",
                    font=(FONT_FAMILY, 10),
                ).pack(side="right", padx=8)

        self._gallery_count.configure(
            text=f"{enrolled} of {len(students)} student(s) can be recognized"
        )

    # ── Model ──────────────────────────────────────────────────────────────

    def _on_pipeline_ready(self, success: bool, message: str):
        self._pipeline_ready = success
        level = "success" if success else "error"
        self.after(0, lambda: self._set_status(message, level))

    # ── Camera ─────────────────────────────────────────────────────────────

    def _start_camera(self):
        if pipeline_manager.ready:
            threading.Thread(
                target=pipeline_manager.refresh_gallery,
                daemon=True).start()
        self._active = True   # set before starting thread
        self._start_btn.configure(state="disabled")
        self._stop_btn.configure(state="normal")
        for w in self._recog_scroll.winfo_children():
            w.destroy()
        self._seen_ids = set()
        if pipeline_manager.ready:
            self._set_status("Camera running — looking for faces…", "info")
        else:
            self._set_status(
                "Camera open — recognition starts when model loads…", "info")
        threading.Thread(target=self._camera_loop, daemon=True).start()

    def _stop_camera(self):
        self._active = False
        if self._cap:
            try:
                self._cap.release()
            except Exception:
                pass
            self._cap = None
        self._start_btn.configure(state="normal")
        self._stop_btn.configure(state="disabled")
        self._set_status("Camera stopped.", "info")

    def _camera_loop(self):
        try:
            from face_recognition_module.camera_manager import camera_manager

            waited = 0
            while not camera_manager.ready and waited < 20:
                time.sleep(0.5)
                waited += 0.5

            if not camera_manager.ready:
                cap = cv2.VideoCapture(CAMERA_INDEX, cv2.CAP_MSMF)
                cap.set(cv2.CAP_PROP_FRAME_WIDTH,  CAMERA_WIDTH)
                cap.set(cv2.CAP_PROP_FRAME_HEIGHT, CAMERA_HEIGHT)
                self._cap = cap
                if not cap.isOpened():
                    self.after(0, lambda: self._set_status(
                        "Cannot open camera. Check the connection.", "error"))
                    self._running = False
                    return
                for _ in range(10):
                    cap.read()
                    time.sleep(0.05)
                use_manager = False
            else:
                use_manager = True

            while self._active:   # ← single flag, stops immediately when False
                if use_manager:
                    frame = camera_manager.read()
                    if frame is None:
                        time.sleep(0.01)
                        continue
                else:
                    ret, frame = self._cap.read()
                    if not ret or frame is None:
                        continue

                display = frame.copy()

                # Only run recognition if model is ready
                if pipeline_manager.ready:
                    pipeline_faces = pipeline_manager.pipeline.process_frame(frame)
                else:
                    pipeline_faces = []
                    cv2.putText(
                        display,
                        "Loading recognition model...",
                        (20, 36),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.7,
                        (255, 165, 0), 2, cv2.LINE_AA,
                    )

                for pf in pipeline_faces:
                    x1, y1, x2, y2 = pf.bbox
                    if pf.recognition.matched:
                        color = (0, 200, 0)
                        label = f"{pf.student_name} ({pf.student_code})"
                        sid = pf.recognition.student_id
                        # Add to the recognized list once per session
                        if sid and sid not in self._seen_ids:
                            self._seen_ids.add(sid)
                            name, code = pf.student_name, pf.student_code
                            conf = pf.recognition.confidence
                            self.after(0, lambda n=name, c=code, cf=conf:
                                       self._add_recognized_row(n, c, cf))
                    else:
                        color = (0, 100, 255)
                        label = "Unknown Person"

                    cv2.rectangle(display, (x1, y1), (x2, y2), color, 2)
                    cv2.putText(
                        display,
                        f"{label} {pf.recognition.best_similarity:.0%}",
                        (x1, y1 - 10),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.55, color, 2, cv2.LINE_AA,
                    )

                if not pipeline_faces:
                    cv2.putText(display, "No face detected", (20, 40),
                                cv2.FONT_HERSHEY_SIMPLEX, 0.7,
                                (0, 100, 255), 2, cv2.LINE_AA)

                from PIL import Image, ImageTk
                rgb = cv2.cvtColor(display, cv2.COLOR_BGR2RGB)
                w   = self._cam_label.winfo_width()
                h   = self._cam_label.winfo_height()
                if w < 10 or h < 10:
                    w, h = CAMERA_WIDTH, CAMERA_HEIGHT
                img   = Image.fromarray(rgb).resize((w, h))
                photo = ImageTk.PhotoImage(img)

                def _update(p=photo):
                    try:
                        self._cam_label.configure(image=p, text="")
                        self._photo = p
                    except Exception:
                        pass

                self.after(0, _update)
                time.sleep(0.03)

        except Exception as e:
            self.after(0, lambda: self._set_status(
                f"Camera error: {e}", "error"))
        finally:
            if self._cap:
                try:
                    self._cap.release()
                except Exception:
                    pass
                self._cap = None
            self._active = False
            self.after(0, lambda: self._start_btn.configure(state="normal"))
            self.after(0, lambda: self._stop_btn.configure(state="disabled"))

    # ── Recognized list ─────────────────────────────────────────────────────

    def _add_recognized_row(self, name: str, code: str, conf: float):
        row = ctk.CTkFrame(
            self._recog_scroll, fg_color="#e6f4ea",
            corner_radius=6, height=42,
        )
        row.pack(fill="x", pady=2)
        row.pack_propagate(False)
        ctk.CTkLabel(
            row, text=f"✅ {name}", anchor="w",
            font=(FONT_FAMILY, FONT_SIZE_SMALL, "bold"),
        ).pack(side="left", padx=8)
        ctk.CTkLabel(
            row, text=f"{code}  •  {conf:.0%}", anchor="e",
            text_color="#5f6368", font=(FONT_FAMILY, 10),
        ).pack(side="right", padx=8)

    # ── Helpers ─────────────────────────────────────────────────────────────

    def _set_status(self, msg: str, level: str = "info"):
        colors = {"info": "#5f6368", "success": "#34a853", "error": "#ea4335"}
        self._status_label.configure(
            text=msg, text_color=colors.get(level, "#5f6368")
        )
