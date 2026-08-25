#!/usr/bin/env python3
"""Zip generated sources and STL for a task."""
import argparse
import os
import zipfile
import sys

def main():
    p = argparse.ArgumentParser(description="Zip generated CAD artifacts")
    p.add_argument("--task-dir", required=True, help="Task directory (e.g. artifacts/desk-bin-001)")
    p.add_argument("--out", required=True, help="Output zip path")
    p.add_argument("--src", default="src", help="Source subdirectory name (default: src)")
    args = p.parse_args()

    if not os.path.isdir(args.task_dir):
        print(f"Error: task dir not found: {args.task_dir}", file=sys.stderr)
        return 1

    src_dir = os.path.join(args.task_dir, args.src)
    stl_file = os.path.join(args.task_dir, "model.stl")
    manifest = os.path.join(src_dir, "codegen_manifest.json")

    if not os.path.isdir(src_dir):
        print(f"Error: source dir not found: {src_dir}", file=sys.stderr)
        return 1

    with zipfile.ZipFile(args.out, "w", zipfile.ZIP_DEFLATED) as zf:
        for root, _, files in os.walk(src_dir):
            for fname in files:
                path = os.path.join(root, fname)
                arcname = os.path.join("src", os.path.relpath(path, src_dir))
                zf.write(path, arcname)
        if os.path.exists(stl_file):
            zf.write(stl_file, os.path.basename(stl_file))
        if os.path.exists(manifest):
            zf.write(manifest, os.path.join("src", os.path.basename(manifest)))

    print(f"[zip] wrote {args.out}")
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
