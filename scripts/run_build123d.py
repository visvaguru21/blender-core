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

    output_path = os.path.abspath(args.out)
    os.makedirs(os.path.dirname(output_path) or ".", exist_ok=True)
    # Run script in its directory so relative paths work while allowing the
    # generated script to honor the caller's explicit output destination.
    script_dir = os.path.dirname(os.path.abspath(args.script)) or "."
    old_cwd = os.getcwd()
    previous_output = os.environ.get("BLENDER_CORE_BUILD123D_OUTPUT")
    try:
        os.environ["BLENDER_CORE_BUILD123D_OUTPUT"] = output_path
        os.chdir(script_dir)
        runpy.run_path(args.script, run_name="__main__")
    finally:
        os.chdir(old_cwd)
        if previous_output is None:
            os.environ.pop("BLENDER_CORE_BUILD123D_OUTPUT", None)
        else:
            os.environ["BLENDER_CORE_BUILD123D_OUTPUT"] = previous_output

    if not os.path.exists(output_path):
        print(f"Warning: {output_path} was not created by script.", file=sys.stderr)
        return 1

    print(f"[build123d] wrote {output_path}")
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
