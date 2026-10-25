#!/usr/bin/env python3
"""Render every measured CAD entry with Blender or the deterministic CPU fallback."""
from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
from artifact_identity import render_record_is_current, require_current_geometry

ROOT = Path(__file__).resolve().parents[2]


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--blender", default=os.environ.get("BLENDER") or shutil.which("blender"), help="Blender executable (or set BLENDER)")
    parser.add_argument("--id", help="Render one entry id")
    parser.add_argument("--renderer", choices=("auto", "blender", "cpu"), default="auto", help="Renderer; auto uses Blender and falls back to the CPU rasterizer")
    parser.add_argument("--force", action="store_true", help="Render again even when all selected evidence is current")
    args = parser.parse_args()
    manifest = ROOT / "pipeline" / "output" / "geometry" / "manifest.json"
    if not manifest.exists():
        print("Geometry manifest is missing. Run pipeline/geometry/generate.py first.", file=sys.stderr)
        return 2
    data = json.loads(manifest.read_text())
    geometry = [record for record in data["entries"] if not args.id or record["id"] == args.id]
    if args.id and not geometry:
        raise ValueError(f"No measured geometry entry: {args.id}")
    require_current_geometry(ROOT, geometry)
    if args.renderer == "auto" and not args.force:
        accepted = {record["id"]: record for record in data.get("renders", [])}
        if geometry and all(
            record["id"] in accepted and render_record_is_current(accepted[record["id"]], record, manifest.parent / record["id"])
            for record in geometry
        ):
            print(f"Reused {len(geometry)} unchanged renders; no models require rendering.")
            return 0
    if args.renderer == "cpu" or (args.renderer == "auto" and not args.blender):
        print("Using the deterministic CPU renderer.")
        return run_cpu(args, pending_only=args.renderer == "auto" and not args.id and not args.force)
    if not args.blender:
        print("Blender was requested but not found on PATH.", file=sys.stderr)
        return 2
    command = [args.blender, "--background", "--factory-startup", "--python-exit-code", "1", "--python", str(ROOT / "pipeline" / "geometry" / "render_blender.py"), "--", "--root", str(ROOT)]
    if args.id:
        command += ["--id", args.id]
    elif args.renderer == "auto" and not args.force:
        command += ["--pending-only", "1"]
    rendered = subprocess.run(command, cwd=ROOT, check=False).returncode
    if rendered == 0:
        passes = [sys.executable, str(ROOT / "pipeline" / "geometry" / "render_passes.py"), "--root", str(ROOT)]
        if args.id:
            passes += ["--id", args.id]
        rendered = subprocess.run(passes, cwd=ROOT, check=False).returncode
    if rendered == 0:
        return 0
    if args.renderer == "blender":
        return rendered
    print(f"Blender render failed with status {rendered}; finishing with the deterministic CPU renderer.", file=sys.stderr)
    return run_cpu(args, pending_only=not args.id and not args.force)


def run_cpu(args, pending_only: bool = False) -> int:
    command = [sys.executable, str(ROOT / "pipeline" / "geometry" / "render_cpu.py"), "--root", str(ROOT)]
    if args.id:
        command += ["--id", args.id]
    if pending_only:
        command.append("--pending-only")
    return subprocess.run(command, cwd=ROOT, check=False).returncode


if __name__ == "__main__":
    raise SystemExit(main())
