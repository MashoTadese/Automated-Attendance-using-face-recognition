"""
face_recognition_module/recognizer.py
-----------------------------------
Matches a live face embedding against all registered embeddings.

How matching works (defense explanation):
  1. A detected face is converted to a 512-number embedding.
  2. We already stored one or more embeddings per registered student.
  3. For every registered student we compute the cosine similarity
     between the live embedding and each of their stored embeddings.
  4. The best similarity wins. If it is at or above the threshold
     (default 0.40), the face is labelled with that student.
     Below the threshold, the face is "Unknown" and is NOT recorded.
"""

from dataclasses import dataclass
from typing import Optional, Dict, List

import numpy as np

from config.settings import RECOGNITION_THRESHOLD
from face_recognition_module.encoder import FaceEncoder


@dataclass
class RecognitionResult:
    """Outcome of matching one live face against the gallery."""
    student_id: Optional[int]        # database PK, None if unknown
    best_similarity: float           # highest cosine similarity found
    threshold: float
    matched: bool                     # True → above threshold

    @property
    def confidence(self) -> float:
        """Similarity score clamped to 0–1 for display and storage."""
        return float(np.clip(self.best_similarity, 0.0, 1.0))


class FaceRecognizer:
    """
    Holds a working copy of the embedding gallery in memory for speed.
    Call refresh() after any enrollment change so the gallery is current.
    """

    def __init__(self, threshold: float = RECOGNITION_THRESHOLD):
        self.threshold = threshold
        self._gallery: Dict[int, List[np.ndarray]] = {}
        self.refresh()

    def refresh(self):
        """Reload all stored embeddings from the database."""
        self._gallery = FaceEncoder.load_all_embeddings()

    @property
    def enrolled_students(self) -> int:
        return len(self._gallery)

    def identify(self, live_embedding: np.ndarray) -> RecognitionResult:
        """
        Compare one live embedding to the whole gallery.
        Returns the best-matching student, or None if below threshold.
        """
        if not self._gallery or live_embedding is None:
            return RecognitionResult(None, 0.0, self.threshold, False)

        live = np.asarray(live_embedding, dtype=np.float32)
        norm = np.linalg.norm(live)
        if norm == 0:
            return RecognitionResult(None, 0.0, self.threshold, False)
        live = live / norm  # cosine similarity needs unit vectors

        best_student = None
        best_sim = -1.0

        for student_id, stored_list in self._gallery.items():
            # Stack all of this student's embeddings → one matrix multiply.
            mat = np.stack(stored_list).astype(np.float32)
            mat /= np.linalg.norm(mat, axis=1, keepdims=True)
            sims = mat @ live                    # cosine similarities
            sim = float(sims.max())
            if sim > best_sim:
                best_sim = sim
                best_student = student_id

        matched = best_sim >= self.threshold
        return RecognitionResult(
            student_id=best_student if matched else None,
            best_similarity=max(best_sim, 0.0),
            threshold=self.threshold,
            matched=matched,
        )
