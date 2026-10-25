#!/usr/bin/env python3
"""Prove a second complete build leaves geometry and published files unchanged."""
from __future__ import annotations

import hashlib
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]


def snapshot():
    return {
        str(path.relative_to(ROOT)): (path.stat().st_mtime_ns, hashlib.sha256(path.read_bytes()).hexdigest())
        for folder in (ROOT / "pipeline/output/geometry", ROOT / "public")
        for path in folder.rglob("*") if path.is_file()
    }


def main():
    before = snapshot()
    for script in ("pipeline/geometry/generate.py", "pipeline/geometry/render.py", "scripts/build_catalog.py", "scripts/export_rasters.py"):
        subprocess.run([sys.executable, str(ROOT / script)], cwd=ROOT, check=True)
    after = snapshot()
    changed = sorted(path for path in before.keys() | after.keys() if before.get(path) != after.get(path))
    if changed:
        raise SystemExit("Unchanged build rewrote artifacts:\n" + "\n".join(changed[:30]))
    print(f"Incremental build passed: all {len(after)} geometry and published files retained their hashes and timestamps.")


if __name__ == "__main__":
    main()
