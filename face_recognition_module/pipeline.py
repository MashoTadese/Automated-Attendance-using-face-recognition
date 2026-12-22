"""
face_recognition_module/pipeline.py
----------------------------------
The end-to-end pipeline used during live attendance:
webcam frame → detected faces → embeddings → recognition → result.

This module owns the full insightface FaceAnalysis session so the
detector and the ArcFace model share one aligned face object.
"""

from dataclasses import dataclass, field
from typing import List, Optional

import numpy as np

from config.settings import (
    INSIGHTFACE_ROOT,
    INSIGHTFACE_MODEL,
    FACE_DET_SIZE,
    FACE_DET_THRESHOLD,
)
from face_recognition_module.recognizer import FaceRecognizer, RecognitionResult


@dataclass
class PipelineFace:
    """Everything the UI needs to draw and record one face in a frame."""
    bbox: List[int]                 # x1, y1, x2, y2 (pixels, ints)
    det_score: float
    recognition: RecognitionResult
    student_name: str = ""          # filled when the student is known
    student_code: str = ""


class RecognitionPipeline:
    """
    Combines detection + embedding in one insightface session,
    then matches against the gallery via FaceRecognizer.
    """

    def __init__(self, recognizer: Optional[FaceRecognizer] = None):
        from insightface.app import FaceAnalysis

        # InsightFace 2.1 reads from ~/.insightface/models/ by default
        # Models were copied there at setup time — no root override needed
        self._app = FaceAnalysis(
            name=INSIGHTFACE_MODEL,
            providers=["CPUExecutionProvider"],
        )
        self._app.prepare(ctx_id=0, det_size=FACE_DET_SIZE)
        self.recognizer = recognizer or FaceRecognizer()
        self.det_threshold = FACE_DET_THRESHOLD
        # Populated by the caller so names can be resolved without a
        # DB round-trip on every frame: {student_db_id: (name, student_code)}
        self.name_lookup: dict = {}

    def set_name_lookup(self, lookup: dict):
        self.name_lookup = lookup

    def process_frame(self, frame_bgr: np.ndarray) -> List[PipelineFace]:
        """Detect, embed, and identify every face in one BGR frame."""
        raw_faces = self._app.get(frame_bgr)
        out: List[PipelineFace] = []

        for f in raw_faces:
            if float(f.det_score) < self.det_threshold:
                continue

            # normed_embedding is a property, NOT a method — no ()
            emb = f.normed_embedding
            if emb is None:
                continue

            result = self.recognizer.identify(np.asarray(emb, dtype=np.float32))

            name, code = "Unknown Person", ""
            if result.matched and result.student_id in self.name_lookup:
                name, code = self.name_lookup[result.student_id]

            out.append(
                PipelineFace(
                    bbox=[int(v) for v in f.bbox],
                    det_score=float(f.det_score),
                    recognition=result,
                    student_name=name,
                    student_code=code,
                )
            )
        # Largest face first, mirroring the detector ordering.
        out.sort(key=lambda p: (p.bbox[2]-p.bbox[0]) * (p.bbox[3]-p.bbox[1]), reverse=True)
        return out
