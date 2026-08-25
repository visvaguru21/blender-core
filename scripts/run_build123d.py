#!/usr/bin/env python3
"""Run a generated build123d script to produce model.stl."""
import argparse
import os
import runpy
import sys

def main():
    p = argparse.ArgumentParser(description="Run build123d script and export STL")
    p.add_argument("--script", required=True, help="Input build123d .py file")
    p.add_argument("--out", default="model.stl", help="Output STL path (default: model.stl)")
    args = p.parse_args()

    if not os.path.exists(args.script):
        print(f"Error: script not found: {args.script}", file=sys.stderr)
        return 1

    # Ensure build123d is available
    try:
        import build123d
    except ImportError:
        print("Error: build123d not installed. Install with: pip install build123d", file=sys.stderr)
        return 1

    # Run script in its directory so relative paths work
    script_dir = os.path.dirname(os.path.abspath(args.script)) or "."
    old_cwd = os.getcwd()
    try:
        os.chdir(script_dir)
        runpy.run_path(args.script, run_name="__main__")
    finally:
        os.chdir(old_cwd)

    # If script didn't export, try exporting the last created part
    if not os.path.exists(args.out):
        print(f"Warning: {args.out} not created by script; attempting manual export...", file=sys.stderr)
        # This is a fallback; most scripts should export themselves.
        print("No automatic fallback implemented; ensure script calls export_stl().", file=sys.stderr)
        return 1

    print(f"[build123d] wrote {args.out}")
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
