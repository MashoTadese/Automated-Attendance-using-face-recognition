"""Print the clean project structure."""
import os, sys

base = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
skip = {"__pycache__", ".git"}

for root, dirs, files in os.walk(base):
    dirs[:] = [d for d in sorted(dirs) if d not in skip]
    rel = os.path.relpath(root, base)
    if rel == ".":
        rel = "automated-attendance-system/"
    depth = rel.count(os.sep)
    indent = "  " * depth
    folder = os.path.basename(root) + "/"
    print(f"{indent}📁 {folder}")
    for f in sorted(files):
        size = os.path.getsize(os.path.join(root, f))
        unit = f"{size/1024/1024:.1f} MB" if size > 100000 else f"{size/1024:.0f} KB"
        print(f"{indent}  📄 {f}  ({unit})")
