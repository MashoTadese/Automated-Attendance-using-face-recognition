"""
face_recognition_module/camera_manager.py
-----------------------------------------
Singleton camera manager.

Opens the webcam ONCE at app startup in a background thread
so by the time the user clicks any camera button, the camera
is already open and ready. Frames are served instantly.

Usage:
    from face_recognition_module.camera_manager import camera_manager

    # Start warming up at app launch (non-blocking)
    camera_manager.start()

    # Read a frame (returns None if not ready yet)
    frame = camera_manager.read()

    # Release when app closes
    camera_manager.release()
"""

import threading
import time
import cv2
import numpy as np
from config.settings import CAMERA_INDEX, CAMERA_WIDTH, CAMERA_HEIGHT, CAMERA_FPS


class CameraManager:

    def __init__(self):
        self._cap      = None
        self._lock     = threading.Lock()
        self._ready    = False
        self._error    = ""
        self._opening  = False
        self._latest_frame = None
        self._frame_lock   = threading.Lock()
        self._running      = False
        self._thread       = None

    # ── Public API ─────────────────────────────────────────────────────────

    @property
    def ready(self) -> bool:
        return self._ready

    @property
    def error(self) -> str:
        return self._error

    @property
    def opening(self) -> bool:
        return self._opening

    def start(self):
        """
        Open the camera in a background thread.
        Safe to call multiple times — only opens once.
        """
        with self._lock:
            if self._ready or self._opening:
                return
            self._opening = True
        threading.Thread(target=self._open_camera, daemon=True).start()

    def read(self):
        """
        Return the latest frame (numpy BGR array) or None if not ready.
        Non-blocking — always returns immediately.
        """
        with self._frame_lock:
            if self._latest_frame is not None:
                return self._latest_frame.copy()
        return None

    def release(self):
        """Stop the capture loop and release the camera."""
        self._running = False
        time.sleep(0.2)
        with self._lock:
            if self._cap:
                self._cap.release()
                self._cap   = None
                self._ready = False

    def restart(self):
        """Re-open the camera after it was released."""
        self._ready   = False
        self._error   = ""
        self._opening = False
        self.start()

    # ── Internal ───────────────────────────────────────────────────────────

    def _open_camera(self):
        try:
            cap = cv2.VideoCapture(CAMERA_INDEX, cv2.CAP_MSMF)
            cap.set(cv2.CAP_PROP_FRAME_WIDTH,  CAMERA_WIDTH)
            cap.set(cv2.CAP_PROP_FRAME_HEIGHT, CAMERA_HEIGHT)
            cap.set(cv2.CAP_PROP_FPS,          CAMERA_FPS)

            if not cap.isOpened():
                self._error   = "No camera found. Connect a webcam."
                self._opening = False
                return

            with self._lock:
                self._cap     = cap
                self._ready   = True
                self._opening = False
                self._error   = ""

            # Keep reading frames in background so they are always fresh
            self._running = True
            self._capture_loop()

        except Exception as e:
            self._error   = str(e)
            self._opening = False
            self._ready   = False

    def _capture_loop(self):
        """Continuously grab frames so read() is always instant."""
        while self._running:
            if self._cap and self._cap.isOpened():
                ret, frame = self._cap.read()
                if ret and frame is not None:
                    with self._frame_lock:
                        self._latest_frame = frame
            time.sleep(0.015)   # ~60 FPS capture rate


# Single shared instance
camera_manager = CameraManager()
