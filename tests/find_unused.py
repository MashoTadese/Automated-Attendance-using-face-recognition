"""
tests/find_unused.py
--------------------
Scans all Python files and identifies which ones are
actually imported/used by the application.
"""
import os, sys, ast, pathlib

BASE = pathlib.Path(r"d:\Computer vision project\automated-attendance-system")

# Collect every .py file (excluding __pycache__, .insightface, tests)
all_py = []
for f in BASE.rglob("*.py"):
    rel = f.relative_to(BASE)
    parts = rel.parts
    if any(p in ("__pycache__", ".insightface") for p in parts):
        continue
    all_py.append(f)

print(f"\nTotal .py files found: {len(all_py)}\n")

# Build a set of all module names imported anywhere in the project
imported_modules = set()
for f in all_py:
    try:
        tree = ast.parse(f.read_text(encoding="utf-8", errors="ignore"))
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    imported_modules.add(alias.name.split(".")[0])
            elif isinstance(node, ast.ImportFrom):
                if node.module:
                    imported_modules.add(node.module.split(".")[0])
    except Exception:
        pass

# Check each file
print(f"{'File':<55} {'Status'}")
print("-" * 70)

unused = []
used   = []

# Files that are entry points (not imported but are run directly)
entry_points = {"main", "verify_all", "check_recent_changes",
                "find_unused", "check_structure", "test_recognition"}

for f in sorted(all_py):
    rel  = str(f.relative_to(BASE)).replace("\\", "/")
    stem = f.stem

    # __init__ files are always needed
    if stem == "__init__":
        used.append(rel)
        print(f"  {rel:<53} KEEP  (package init)")
        continue

    # Entry points
    if stem in entry_points:
        used.append(rel)
        print(f"  {rel:<53} KEEP  (entry point / test)")
        continue

    # Check if this module name appears in any import statement
    # Convert path to module name: ui/app.py -> app, ui/components/sidebar.py -> sidebar
    if stem in imported_modules:
        used.append(rel)
        print(f"  {rel:<53} KEEP  (imported)")
    else:
        # Double-check by searching raw text for the filename
        name_found = False
        for other in all_py:
            if other == f:
                continue
            try:
                src = other.read_text(encoding="utf-8", errors="ignore")
                if stem in src:
                    name_found = True
                    break
            except Exception:
                pass
        if name_found:
            used.append(rel)
            print(f"  {rel:<53} KEEP  (referenced)")
        else:
            unused.append(rel)
            print(f"  {rel:<53} *** POSSIBLY UNUSED ***")

print(f"\nTotal: {len(used)} used,  {len(unused)} possibly unused")
if unused:
    print("\nPossibly unused files:")
    for u in unused:
        print(f"  - {u}")
