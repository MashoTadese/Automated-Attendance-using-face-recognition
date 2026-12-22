"""
face_recognition_module/pipeline_manager.py
-------------------------------------------
Singleton manager that loads the InsightFace pipeline ONCE at startup
and shares it across all UI pages.

Usage:
    from face_recognition_module.pipeline_manager import pipeline_manager

    # Start loading in background (call once at app startup)
    pipeline_manager.start_loading()

    # Check if ready
    if pipeline_manager.ready:
        faces = pipeline_manager.pipeline.process_frame(frame)

    # Reload the student gallery after new enrollments
    pipeline_manager.refresh_gallery()
"""

import threading
from typing import Optional, Callable


class PipelineManager:

    def __init__(self):
        self._pipeline      = None
        self._loading       = False
        self._ready         = False
        self._error: str    = ""
        self._callbacks: list = []   # notified when loading finishes
        self._lock          = threading.Lock()

    # ── Public API ─────────────────────────────────────────────────────────

    @property
    def ready(self) -> bool:
        return self._ready

    @property
    def loading(self) -> bool:
        return self._loading

    @property
    def error(self) -> str:
        return self._error

    @property
    def pipeline(self):
        return self._pipeline

    def start_loading(self, on_ready: Optional[Callable] = None):
        """
        Begin loading the pipeline in a background thread.
        on_ready(success: bool, message: str) is called when done.
        Safe to call multiple times — only loads once.
        """
        if on_ready:
            self._callbacks.append(on_ready)

        with self._lock:
            if self._ready or self._loading:
                # Already done or in progress — fire callback immediately if ready
                if self._ready and on_ready:
                    on_ready(True, "Model already loaded.")
                return
            self._loading = True

        threading.Thread(target=self._load, daemon=True).start()

    def refresh_gallery(self):
        """
        Reload student embeddings from the database into the recognizer.
        Call this after any new face enrollment.
        """
        if self._ready and self._pipeline:
            try:
                from services.student_service import StudentService
                self._pipeline.recognizer.refresh()
                self._pipeline.set_name_lookup(StudentService().name_lookup())
            except Exception:
                pass

    def enrolled_count(self) -> int:
        if self._ready and self._pipeline:
            return self._pipeline.recognizer.enrolled_students
        return 0

    # ── Internal ───────────────────────────────────────────────────────────

    def _load(self):
        try:
            from face_recognition_module.pipeline import RecognitionPipeline
            from face_recognition_module.recognizer import FaceRecognizer
            from services.student_service import StudentService

            recognizer = FaceRecognizer()
            pipeline   = RecognitionPipeline(recognizer=recognizer)
            pipeline.set_name_lookup(StudentService().name_lookup())

            self._pipeline = pipeline
            self._ready    = True
            self._error    = ""
            msg = (f"Model ready — "
                   f"{recognizer.enrolled_students} student(s) enrolled.")
        except Exception as e:
            self._error = str(e)
            self._ready = False
            msg = f"Model load failed: {e}"

        self._loading = False

        # Notify all waiting callbacks
        for cb in self._callbacks:
            try:
                cb(self._ready, msg)
            except Exception:
                pass
        self._callbacks.clear()


# Single shared instance used by all UI pages
pipeline_manager = PipelineManager()
