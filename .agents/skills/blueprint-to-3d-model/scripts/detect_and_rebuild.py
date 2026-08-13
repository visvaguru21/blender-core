#!/usr/bin/env python3
"""Analyzes input 3D mesh (STL/GLB/OBJ), detects geometric primitives, generates parameterized build123d Python script, and outputs genuine BREP STEP, 3MF, STL, SVG deliverables."""

import argparse
import json
import os
import sys

try:
    from model_qa import detect_primitives, generate_build123d_code
    MODEL_QA_AVAILABLE = True
except ImportError:
    MODEL_QA_AVAILABLE = False


def main():
    parser = argparse.ArgumentParser(description="Analyze 3D mesh, detect CAD primitives, emit parameterized build123d code, and build BREP STEP deliverables.")
    parser.add_argument("input_mesh", help="Path to input 3D mesh file (.stl, .glb, .obj)")
    parser.add_argument("--outdir", help="Output directory for generated CAD script and artifacts", default=None)
    args = parser.parse_args()

    if not MODEL_QA_AVAILABLE:
        print("ERROR: model_qa package is not installed. Install with: pip install -e tools/model_qa")
        sys.exit(1)

    mesh_file = args.input_mesh
    if not os.path.exists(mesh_file):
        print(f"ERROR: Input mesh file not found: {mesh_file}")
        sys.exit(1)

    outdir = args.outdir
    if not outdir:
        mesh_name = os.path.splitext(os.path.basename(mesh_file))[0]
        outdir = os.path.join("artifacts", f"rebuild_{mesh_name}")

    os.makedirs(outdir, exist_ok=True)

    print(f"Analyzing mesh geometry: {mesh_file}...")
    primitives = detect_primitives(mesh_file)
    print(f"Detected Shape Type: {primitives.get('shape_type')}")
    print(json.dumps(primitives, indent=2))

    # 1. Generate build_spec.json
    spec_data = {
        "task_id": os.path.basename(outdir),
        "source": {"type": "SPEC", "files": [mesh_file]},
        "target": "cad-step",
        "pipeline": "reconstruct-rebuild",
        "tier": 2,
        "units": "mm",
        "orientation": "z-up",
        "origin": "base-center",
        "dimensions": [],
        "assumptions": [],
        "deliverables": [
            {"format": "STEP", "path": os.path.join(outdir, "model.step")},
            {"format": "STL", "path": os.path.join(outdir, "model.stl")},
            {"format": "3MF", "path": os.path.join(outdir, "model.3mf")},
            {"format": "SVG", "path": os.path.join(outdir, "drawing.svg")}
        ],
        "gates_required": ["G1", "G2", "G3", "G4"]
    }

    if primitives.get("shape_type") == "CYLINDER":
        cyl = primitives.get("cylinder", {})
        spec_data["dimensions"].append({"name": "outer_diameter", "value": cyl.get("outer_diameter"), "unit": "mm", "confidence": "OBSERVED"})
        spec_data["dimensions"].append({"name": "height", "value": cyl.get("height"), "unit": "mm", "confidence": "OBSERVED"})
    else:
        box = primitives.get("box", {})
        spec_data["dimensions"].append({"name": "width", "value": box.get("width"), "unit": "mm", "confidence": "OBSERVED"})
        spec_data["dimensions"].append({"name": "length", "value": box.get("length"), "unit": "mm", "confidence": "OBSERVED"})
        spec_data["dimensions"].append({"name": "height", "value": box.get("height"), "unit": "mm", "confidence": "OBSERVED"})

    spec_path = os.path.join(outdir, "build_spec.json")
    with open(spec_path, "w", encoding="utf-8") as f:
        json.dump(spec_data, f, indent=2)

    # 2. Emit Parameterized build123d Script
    cad_code = generate_build123d_code(primitives)
    cad_script_path = os.path.join(outdir, "rebuilt_part.py")
    with open(cad_script_path, "w", encoding="utf-8") as f:
        f.write(cad_code)
    print(f"Emitted CAD build script: {cad_script_path}")

    # 3. Execute CAD Build
    print(f"Executing build123d CAD build into {outdir}...")
    res = os.system(f"{sys.executable} {cad_script_path} --outdir {outdir}")

    if res == 0:
        print(f"✓ Rebuild complete! Deliverables exported to: {outdir}")
        sys.exit(0)
    else:
        print("ERROR: CAD script build failed.")
        sys.exit(1)


if __name__ == "__main__":
    main()
