#!/usr/bin/env python3
"""Compile a generated .scad file to STL using OpenSCAD CLI."""
import argparse
import os
import subprocess
import sys

def main():
    p = argparse.ArgumentParser(description="Compile OpenSCAD .scad to .stl")
    p.add_argument("--scad", required=True, help="Input .scad file")
    p.add_argument("--out", required=True, help="Output .stl file")
    p.add_argument("--openscad", default="openscad", help="OpenSCAD executable (default: openscad)")
    args = p.parse_args()

    if not os.path.exists(args.scad):
        print(f"Error: .scad file not found: {args.scad}", file=sys.stderr)
        return 1

    cmd = [args.openscad, "-o", args.out, args.scad]
    print("[compile]", " ".join(cmd))
    result = subprocess.run(cmd)
    if result.returncode != 0:
        print(f"OpenSCAD failed with exit code {result.returncode}", file=sys.stderr)
        return result.returncode

    if not os.path.exists(args.out):
        print(f"Error: STL not created at {args.out}", file=sys.stderr)
        return 1

    print(f"[compile] wrote {args.out}")
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
