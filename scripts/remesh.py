#!/usr/bin/env python3
"""
remesh.py - CLI tool for automated, verified remeshing using Smart Remesh in blender-core.

Usage:
  python3 scripts/remesh.py <input-model> [--out <output-path>] [--mode organic|hardsurface|loopdrop|clean] [options]

Examples:
  # Organic 100% quad remesh with target 3000 faces
  python3 scripts/remesh.py model.stl --out model_quads.stl --mode organic --faces 3000

  # CAD / Boolean hard-surface planar rebuild
  python3 scripts/remesh.py cad_bracket.stl --out cad_clean.stl --mode hardsurface

  # Eliminate redundant coplanar loops along extrusions/cylinders
  python3 scripts/remesh.py cylinder.obj --out cylinder_decimated.obj --mode loopdrop --flat-below 1.0
"""

import os
import sys
import json
import shutil
import argparse
import subprocess
from pathlib import Path


def find_blender():
    """Locate Blender binary across PATH and macOS standard locations."""
    for candidate in [
        shutil.which("blender"),
        "/opt/homebrew/bin/blender",
        "/Applications/Blender.app/Contents/MacOS/Blender",
        "/usr/local/bin/blender",
    ]:
        if candidate and os.path.isfile(candidate) and os.access(candidate, os.X_OK):
            return candidate
    return None


def format_table(rows):
    """Simple terminal table formatter."""
    if not rows:
        return ""
    col_widths = [max(len(str(row[i])) for row in rows) for i in range(len(rows[0]))]
    out = []
    header = " | ".join(str(rows[0][i]).ljust(col_widths[i]) for i in range(len(rows[0])))
    separator = "-+-".join("-" * w for w in col_widths)
    out.append(header)
    out.append(separator)
    for row in rows[1:]:
        out.append(" | ".join(str(row[i]).ljust(col_widths[i]) for i in range(len(row))))
    return "\n".join(out)


def main():
    parser = argparse.ArgumentParser(
        description="Smart Remesh CLI for blender-core",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=__doc__
    )
    parser.add_argument("input", nargs="?", help="Path to input 3D model (.stl, .obj, .ply, .blend)")
    parser.add_argument("--out", default=None, help="Path to output 3D model (default: <stem>_<mode>.<ext>)")
    parser.add_argument("--mode", choices=["organic", "hardsurface", "loopdrop", "clean"], default="organic",
                        help="Remesh mode (default: organic)")
    
    # Organic options
    parser.add_argument("--faces", type=int, default=2000, help="Target face count for organic mode")
    parser.add_argument("--edge-length", type=float, default=None, help="Target quad edge length")
    parser.add_argument("--crease-angle", type=float, default=None, help="Override crease angle in degrees")
    parser.add_argument("--dominant", action="store_true", help="Allow tri/quad dominant instead of pure quads")
    parser.add_argument("--no-auto-crease", action="store_true", help="Disable auto crease detection")
    parser.add_argument("--no-auto-calibrate", action="store_true", help="Disable target face calibration")
    parser.add_argument("--no-auto-search", action="store_true", help="Disable parameter search")

    # Loop drop options
    parser.add_argument("--flat-below", type=float, default=1.0, help="Flatness angle threshold for loop drop")
    parser.add_argument("--drop-every", type=int, default=0, help="Drop every Nth loop (0 = off)")
    parser.add_argument("--axis", choices=["all", "x", "y", "z"], default="all", help="Axis filter for loop drop")

    # Clean options
    parser.add_argument("--clean-amount", type=float, default=100.0, help="Percent to clean between lines (0-100)")

    # General
    parser.add_argument("--object-name", default=None, help="Name of object to remesh in multi-object scenes")
    parser.add_argument("--json", default=None, help="Save execution summary to JSON file")
    parser.add_argument("--quiet", action="store_true", help="Suppress Blender console stream")
    parser.add_argument("--blender", default=None, help="Path to Blender binary")
    parser.add_argument("--check", action="store_true",
                        help="Check whether the selected Blender can load Smart Remesh and exit")

    args = parser.parse_args()

    blender_bin = args.blender or find_blender()
    if not blender_bin:
        print("Error: Blender binary not found. Please install Blender or provide --blender.", file=sys.stderr)
        sys.exit(1)

    # Script location
    repo_root = Path(__file__).resolve().parent.parent
    ops_script = repo_root / "scripts" / "blender" / "smart_remesh_ops.py"
    if not ops_script.is_file():
        print(f"Error: Ops script not found at {ops_script}", file=sys.stderr)
        sys.exit(1)

    if args.check:
        probe = subprocess.run(
            [blender_bin, "--background", "--python-exit-code", "1", "--python", str(ops_script), "--", "--probe-extension"],
            stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
        )
        probe_result = None
        for line in probe.stdout.splitlines():
            if line.startswith("__SMART_REMESH_PROBE__="):
                probe_result = json.loads(line.split("=", 1)[1])
                break
        if not probe_result:
            print("Smart Remesh probe did not return a status.", file=sys.stderr)
            print((probe.stderr or probe.stdout).strip(), file=sys.stderr)
            sys.exit(probe.returncode or 1)
        print(json.dumps(probe_result, sort_keys=True))
        sys.exit(0 if probe_result["available"] else 2)

    if not args.input:
        parser.error("input is required unless --check is used")
    input_path = os.path.abspath(args.input)
    if not os.path.isfile(input_path):
        print(f"Error: Input file does not exist: {input_path}", file=sys.stderr)
        sys.exit(1)

    # Determine default output
    if args.out:
        out_path = os.path.abspath(args.out)
    else:
        p = Path(input_path)
        out_path = str(p.parent / f"{p.stem}_{args.mode}{p.suffix}")

    # Build Blender command
    cmd = [
        blender_bin,
        "--background",
        "--python-exit-code", "1",
        "--python", str(ops_script),
        "--",
        "--input", input_path,
        "--output", out_path,
        "--mode", args.mode,
    ]

    if args.object_name:
        cmd += ["--object-name", args.object_name]

    if args.mode == "organic":
        cmd += ["--faces", str(args.faces)]
        if args.edge_length is not None:
            cmd += ["--edge-length", str(args.edge_length)]
        if args.crease_angle is not None:
            cmd += ["--crease-angle", str(args.crease_angle)]
        if args.dominant:
            cmd.append("--dominant")
        if args.no_auto_crease:
            cmd.append("--no-auto-crease")
        if args.no_auto_calibrate:
            cmd.append("--no-auto-calibrate")
        if args.no_auto_search:
            cmd.append("--no-auto-search")

    elif args.mode == "loopdrop":
        cmd += ["--flat-below", str(args.flat_below)]
        cmd += ["--drop-every", str(args.drop_every)]
        cmd += ["--axis", args.axis]

    elif args.mode == "clean":
        cmd += ["--clean-amount", str(args.clean_amount)]

    if args.json:
        cmd += ["--json-out", os.path.abspath(args.json)]

    print(f"[remesh] Processing '{Path(input_path).name}' in '{args.mode}' mode...")
    
    proc = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)

    result_json = None
    for line in proc.stdout.splitlines():
        if line.startswith("__SMART_REMESH_RESULT__="):
            try:
                result_json = json.loads(line.split("=", 1)[1])
            except Exception:
                pass
        elif not args.quiet and ("[smart_remesh]" in line or "Info:" in line or "Warning:" in line):
            print(f"  {line.strip()}")

    if proc.returncode != 0 or not result_json:
        print(f"\n[remesh] Execution failed (exit code {proc.returncode}):", file=sys.stderr)
        if proc.stderr:
            print(proc.stderr.strip(), file=sys.stderr)
        tail = "\n".join(proc.stdout.splitlines()[-15:])
        print(f"Blender output:\n{tail}", file=sys.stderr)
        sys.exit(proc.returncode or 1)

    # Print formatted comparison report
    b = result_json["before"]
    a = result_json["after"]
    red = result_json["reduction"]

    v_chg = f"-{red['vertices_pct']}%" if red['vertices_pct'] >= 0 else f"+{-red['vertices_pct']}%"
    f_chg = f"-{red['faces_pct']}%" if red['faces_pct'] >= 0 else f"+{-red['faces_pct']}%"

    table_data = [
        ["Metric", "Before", "After", "Change"],
        ["Vertices", f"{b['vertices']:,}", f"{a['vertices']:,}", v_chg],
        ["Faces", f"{b['faces']:,}", f"{a['faces']:,}", f_chg],
        ["Quads", f"{b['quads']:,}", f"{a['quads']:,}", f"{a['quad_ratio']*100:.1f}% quads"],
        ["Tris", f"{b['tris']:,}", f"{a['tris']:,}", f"{a['tris']}"],
        ["N-gons", f"{b['ngons']:,}", f"{a['ngons']:,}", f"{a['ngons']}"],
        ["Watertight", "Yes" if b["is_watertight"] else "No", "Yes" if a["is_watertight"] else "No", "OK" if a["is_watertight"] else "Open"],
    ]

    print("\n" + "=" * 55)
    print(f" SMART REMESH SUMMARY ({args.mode.upper()}) - {result_json['elapsed_seconds']}s")
    print("=" * 55)
    print(format_table(table_data))
    print("-" * 55)
    print(f"Dimensions: {a['dimensions']}")
    print(f"Output File: {result_json['output_path']}")
    print("=" * 55 + "\n")


if __name__ == "__main__":
    main()
