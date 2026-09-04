#!/usr/bin/env python3
"""Run a generated Blender script in background to produce STL."""
import argparse
import os
import subprocess
import sys

def find_blender():
    for exe in ("blender", "/Applications/Blender.app/Contents/MacOS/Blender", "C:\\Program Files\\Blender Foundation\\Blender\\blender.exe"):
        try:
            subprocess.run([exe, "--version"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=True)
            return exe
        except Exception:
            continue
    return None

def main():
    p = argparse.ArgumentParser(description="Run Blender script and export STL")
    p.add_argument("--script", required=True, help="Input Blender .py file")
    p.add_argument("--out", default="model.stl", help="Output STL path (default: model.stl)")
    p.add_argument("--blender", default=None, help="Blender executable (auto-detected if omitted)")
    args = p.parse_args()

    blender = args.blender or find_blender()
    if not blender:
        print("Error: Blender not found. Install Blender or provide --blender.", file=sys.stderr)
        return 1

    if not os.path.exists(args.script):
        print(f"Error: script not found: {args.script}", file=sys.stderr)
        return 1

    cmd = [blender, "--background", "--python", args.script]
    print("[blender]", " ".join(cmd))
    result = subprocess.run(cmd)
    if result.returncode != 0:
        print(f"Blender failed with exit code {result.returncode}", file=sys.stderr)
        return result.returncode

    if not os.path.exists(args.out):
        print(f"Warning: {args.out} not created; ensure script exports STL.", file=sys.stderr)
        return 1

    print(f"[blender] wrote {args.out}")
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
