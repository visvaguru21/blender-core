#!/usr/bin/env python3
"""Driver script executing build123d CAD definitions or spec files to generate STEP, STL, 3MF, and SVG deliverables."""

import argparse
import json
import os
import sys

try:
    import build123d
    from build123d import (
        BuildPart, Box, Cylinder, Mode, Plane, Unit,
        export_step, export_stl, Mesher, ExportSVG, LineType
    )
    BUILD123D_AVAILABLE = True
except ImportError:
    BUILD123D_AVAILABLE = False


def build_geometry_from_spec(spec_data, output_dir):
    """Fallback generator for basic spec primitives using build123d if script_path not specified."""
    dims = {d["name"]: d["value"] for d in spec_data.get("dimensions", [])}

    # Extract dimensions or default values
    width = dims.get("width", dims.get("outer_diameter", 50.0))
    length = dims.get("length", dims.get("outer_diameter", 50.0))
    height = dims.get("height", 20.0)
    wall_thickness = dims.get("wall_thickness", 2.0)

    with BuildPart() as part:
        if "outer_diameter" in dims:
            radius = dims["outer_diameter"] / 2.0
            Cylinder(radius=radius, height=height)
            if "inner_diameter" in dims:
                inner_r = dims["inner_diameter"] / 2.0
                Cylinder(radius=inner_r, height=height, mode=Mode.SUBTRACT)
        else:
            Box(width, length, height)
            if wall_thickness > 0 and width > 2 * wall_thickness and length > 2 * wall_thickness:
                Box(width - 2 * wall_thickness, length - 2 * wall_thickness, height, mode=Mode.SUBTRACT)

    os.makedirs(output_dir, exist_ok=True)

    # 1. Export STEP
    step_path = os.path.join(output_dir, "model.step")
    export_step(part.part, step_path, unit=Unit.MM)

    # 2. Export STL
    stl_path = os.path.join(output_dir, "model.stl")
    export_stl(part.part, stl_path)

    # 3. Export 3MF
    mf_path = os.path.join(output_dir, "model.3mf")
    try:
        mesher = Mesher()
        mesher.add_shape(part.part)
        mesher.write(mf_path)
    except Exception as e:
        print(f"Warning: 3MF export fallback: {e}")

    # 4. Export SVG 2D Drawing
    svg_path = os.path.join(output_dir, "drawing.svg")
    try:
        exporter = ExportSVG(scale=1.0)
        exporter.add_shape(part.part)
        exporter.write(svg_path)
    except Exception as e:
        print(f"Warning: SVG drawing export fallback: {e}")

    return {
        "step": step_path,
        "stl": stl_path,
        "3mf": mf_path,
        "svg": svg_path
    }


def main():
    parser = argparse.ArgumentParser(description="Build CAD model deliverables (STEP, STL, 3MF, SVG) using build123d.")
    parser.add_argument("spec_or_script", help="Path to build_spec.json or build123d script (.py)")
    parser.add_argument("--outdir", help="Output directory for artifacts", default=None)
    args = parser.parse_args()

    if not BUILD123D_AVAILABLE:
        print("ERROR: build123d is not installed. Cannot build parametric CAD geometry.")
        print("Run: pip install build123d")
        sys.exit(1)

    target_path = args.spec_or_script
    if not os.path.exists(target_path):
        print(f"ERROR: File not found: {target_path}")
        sys.exit(1)

    outdir = args.outdir
    if not outdir:
        if target_path.endswith(".json"):
            outdir = os.path.dirname(target_path)
        else:
            outdir = "artifacts/build_output"

    if target_path.endswith(".json"):
        with open(target_path, "r", encoding="utf-8") as f:
            spec_data = json.load(f)
        outputs = build_geometry_from_spec(spec_data, outdir)
    else:
        # Execute external build123d python script
        print(f"Executing CAD build script: {target_path}")
        res = os.system(f"{sys.executable} {target_path} --outdir {outdir}")
        if res != 0:
            print("ERROR: CAD script execution failed.")
            sys.exit(1)
        outputs = {"status": "Script executed successfully"}

    print(json.dumps({"status": "PASS", "outputs": outputs}, indent=2))
    sys.exit(0)


if __name__ == "__main__":
    main()
