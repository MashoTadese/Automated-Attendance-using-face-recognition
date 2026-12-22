"""
face_recognition_module/detector.py
----------------------------------
Face detection wrapper around InsightFace's SCRFD detector
(det_10g.onnx, part of the buffalo_l pack).

The detector finds every face in a frame and returns:
  - pixel coordinates of the bounding box
  - 5 keypoint positions (eyes, nose, mouth corners)
  - a detection confidence score

The landmarks matter: the recognition model needs them to align
the face before computing the embedding.
"""

from dataclasses import dataclass
from typing import List, Optional

import numpy as np

from config.settings import (
    INSIGHTFACE_ROOT,
    INSIGHTFACE_MODEL,
    FACE_DET_SIZE,
    FACE_DET_THRESHOLD,
)


@dataclass
class DetectedFace:
    """One face found in a frame, with everything the recognizer needs."""
    bbox: np.ndarray                  # shape (4,) → x1, y1, x2, y2 in pixels
    kps: np.ndarray                   # shape (5, 2) landmark points
    det_score: float                  # detector confidence 0–1
    embedding: Optional[np.ndarray] = None   # filled by the recognizer

    @property
    def width(self) -> int:
        return int(self.bbox[2] - self.bbox[0])

    @property
    def height(self) -> int:
        return int(self.bbox[3] - self.bbox[1])


class FaceDetector:
    """
    Wraps the InsightFace FaceAnalysis pipeline but only exposes the
    detection step. Kept separate from the recognizer so each class
    has a single responsibility.
    """

    def __init__(self):
        # Import is done lazily so the UI can start even while the
        # (large) recognition model is still loading in a thread.
        from insightface.app import FaceAnalysis

        self._app = FaceAnalysis(
            name=INSIGHTFACE_MODEL,
            root=INSIGHTFACE_ROOT,
            providers=["CPUExecutionProvider"],
            allowed_modules=["detection"],
        )
        self._app.prepare(ctx_id=0, det_size=FACE_DET_SIZE)
        self.det_threshold = FACE_DET_THRESHOLD

    def detect(self, frame_bgr: np.ndarray) -> List[DetectedFace]:
        """
        Detect all faces in one BGR frame.
        Returns a list of DetectedFace, largest face first.
        """
        faces = self._app.get(frame_bgr)
        result = []
        for f in faces:
            if float(f.det_score) < self.det_threshold:
                continue
            result.append(
                DetectedFace(
                    bbox=np.asarray(f.bbox, dtype=np.float32),
                    kps=np.asarray(f.kps, dtype=np.float32),
                    det_score=float(f.det_score),
                )
            )
        # Biggest face first — usually the person closest to the camera.
        result.sort(key=lambda d: d.width * d.height, reverse=True)
        return result
