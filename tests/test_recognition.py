"""
tests/test_recognition.py
-------------------------
Shows the similarity scores between ALL enrolled students
so you can see exactly why a wrong match is happening.

Usage:
    cd automated-attendance-system
    python tests/test_recognition.py
"""

import sys, os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import numpy as np
import pickle
from database.connection import get_connection
from services.student_service import StudentService

print("\n=== ENROLLED STUDENTS & THEIR EMBEDDINGS ===\n")

svc = StudentService()
students = svc.list_students()

if not students:
    print("No students registered yet.")
    sys.exit()

# Load all embeddings
with get_connection() as conn:
    rows = conn.execute("""
        SELECT fe.student_id, fe.embedding, s.full_name, s.student_id as sid
        FROM face_embeddings fe
        JOIN students s ON s.id = fe.student_id
    """).fetchall()

gallery = {}
for r in rows:
    emb = pickle.loads(r["embedding"])
    key = (r["student_id"], r["full_name"], r["sid"])
    gallery.setdefault(key, []).append(emb)

print(f"{'Student':<30} {'ID':<15} {'Samples':>8}")
print("-" * 60)
for (db_id, name, sid), embs in gallery.items():
    print(f"{name:<30} {sid:<15} {len(embs):>8}")

print(f"\nTotal enrolled: {len(gallery)} students")

if len(gallery) < 2:
    print("\nOnly 1 student enrolled — need at least 2 to check for confusion.")
    sys.exit()

print("\n=== SIMILARITY SCORES BETWEEN STUDENTS ===")
print("(If two students score > 0.50 against each other, they may be confused)\n")

keys   = list(gallery.keys())
embeds = {k: np.mean(gallery[k], axis=0) for k in keys}

# Normalise
for k in keys:
    v = embeds[k]
    embeds[k] = v / (np.linalg.norm(v) + 1e-8)

print(f"{'Student A':<25} {'Student B':<25} {'Similarity':>12} {'Risk':>8}")
print("-" * 75)

for i in range(len(keys)):
    for j in range(i+1, len(keys)):
        ka, kb = keys[i], keys[j]
        sim = float(np.dot(embeds[ka], embeds[kb]))
        risk = "⚠️ HIGH" if sim > 0.50 else ("⚡ MED" if sim > 0.35 else "✅ OK")
        print(f"{ka[1]:<25} {kb[1]:<25} {sim:>12.4f} {risk:>8}")

print("\n=== WITHIN-STUDENT CONSISTENCY ===")
print("(All samples from the same student — higher = more consistent enrollment)\n")
print(f"{'Student':<30} {'Min Sim':>10} {'Max Sim':>10} {'Avg Sim':>10} {'Quality':>10}")
print("-" * 75)

for (db_id, name, sid), embs in gallery.items():
    if len(embs) < 2:
        print(f"{name:<30} {'only 1 sample — re-enroll with more':>42}")
        continue
    mat = np.stack(embs).astype(np.float32)
    mat = mat / (np.linalg.norm(mat, axis=1, keepdims=True) + 1e-8)
    sims = mat @ mat.T
    np.fill_diagonal(sims, 0)
    upper = sims[np.triu_indices_from(sims, k=1)]
    mn, mx, av = upper.min(), upper.max(), upper.mean()
    quality = "✅ Good" if av > 0.60 else ("⚡ Fair" if av > 0.40 else "⚠️ Poor — re-enroll")
    print(f"{name:<30} {mn:>10.4f} {mx:>10.4f} {av:>10.4f} {quality:>10}")

print("\n=== RECOMMENDATION ===")
print(f"Current threshold : 0.50")
print("If a student is being confused with another:")
print("  1. Delete their face data (Student Management → Remove, then re-add)")
print("  2. Re-enroll with BETTER conditions:")
print("     - Good lighting (face well lit, no shadows)")
print("     - Look straight at camera for first 5 samples")
print("     - Slightly turn head left/right for last 5 samples")
print("     - Stay 50-80 cm from camera")
print("  3. If still confused, raise threshold to 0.55 in config/settings.py")
