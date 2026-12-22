"""
face_recognition_module/encoder.py
---------------------------------
Generates the 512-dimensional ArcFace embedding for a face crop
and manages serialisation to/from the database.

Concept (for the defense):
  An "embedding" is a list of 512 numbers produced by a deep neural
  network trained so that photos of the same person map to nearby
  points in this 512-dimensional space, while different people map
  to distant points. Comparing two faces becomes comparing two
  512-number vectors with cosine similarity — no pixel matching.

Serialisation: numpy arrays are stored as BLOBs via pickle protocol 4.
"""

import pickle
from datetime import datetime
from typing import List, Optional

import numpy as np

from config.settings import INSIGHTFACE_ROOT, INSIGHTFACE_MODEL
from database.connection import get_connection
from database.models import FaceEmbedding


def _load_model():
    from insightface.app import FaceAnalysis

    app = FaceAnalysis(
        name=INSIGHTFACE_MODEL,
        root=INSIGHTFACE_ROOT,
        providers=["CPUExecutionProvider"],
        allowed_modules=["recognition"],
    )
    app.prepare(ctx_id=0)
    return app


class FaceEncoder:
    """Produces and stores ArcFace embeddings for a given student."""

    _instances = None   # the model is expensive; cache it at class level

    def __init__(self):
        if FaceEncoder._instances is None:
            FaceEncoder._instances = _load_model()
        self._model = FaceEncoder._instances

    def embed_face(self, face) -> Optional[np.ndarray]:
        """
        Compute the embedding for a face already aligned by the detector.
        `face` is a raw insightface Face object OR anything exposing .normed_embedding().
        """
        emb = face.normed_embedding() if hasattr(face, "normed_embedding") else None
        if emb is None:
            return None
        return np.asarray(emb, dtype=np.float32)

    def compute_embedding_from_aligned(self, aligned_rgb: np.ndarray) -> np.ndarray:
        """
        Run the recognition model on an already-aligned RGB face crop.
        (Used when we keep the insightface pipeline end-to-end.)
        """
        emb = self._model.models["recognition"].get(aligned_rgb)
        return np.asarray(emb, dtype=np.float32)

    # ── Persistence ──────────────────────────────────────────────────────

    @staticmethod
    def save_embedding(student_id: int, embedding: np.ndarray) -> int:
        """Serialise one embedding and insert it. Returns the row id."""
        blob = pickle.dumps(embedding, protocol=4)
        with get_connection() as conn:
            cur = conn.execute(
                "INSERT INTO face_embeddings (student_id, embedding) VALUES (?, ?);",
                (student_id, blob),
            )
            return cur.lastrowid

    @staticmethod
    def save_many(student_id: int, embeddings: List[np.ndarray]):
        """Insert several embeddings (one per enrollment capture)."""
        with get_connection() as conn:
            conn.executemany(
                "INSERT INTO face_embeddings (student_id, embedding) VALUES (?, ?);",
                [(student_id, pickle.dumps(e, protocol=4)) for e in embeddings],
            )

    @staticmethod
    def load_all_embeddings() -> dict:
        """
        Load every stored embedding, grouped by student.
        Returns {student_db_id: [np.ndarray, ...], ...}
        """
        with get_connection() as conn:
            rows = conn.execute(
                """SELECT fe.student_id, fe.embedding
                   FROM face_embeddings fe
                   JOIN students s ON s.id = fe.student_id
                   WHERE s.is_active = 1;"""
            ).fetchall()
        result: dict = {}
        for r in rows:
            emb = pickle.loads(r["embedding"])
            result.setdefault(r["student_id"], []).append(emb)
        return result

    @staticmethod
    def delete_embeddings_for_student(student_id: int):
        """Remove all biometric data belonging to one student (privacy right)."""
        with get_connection() as conn:
            conn.execute(
                "DELETE FROM face_embeddings WHERE student_id = ?;",
                (student_id,),
            )

    @staticmethod
    def count_embeddings(student_id: int) -> int:
        with get_connection() as conn:
            cur = conn.execute(
                "SELECT COUNT(*) AS n FROM face_embeddings WHERE student_id = ?;",
                (student_id,),
            )
            return cur.fetchone()["n"]
