import argparse
import json
import os
import sys

# Ensure repository root is in sys.path
REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "../../../.."))
if REPO_ROOT not in sys.path:
    sys.path.insert(0, REPO_ROOT)

import trimesh

from tools.print_opt.analysis.thickness import compute_thickness_field
from tools.print_opt.analysis.features import detect_features
from tools.print_opt.analysis.sections import compute_cross_sections
from tools.print_opt.analysis.overhangs import analyze_overhangs
from tools.print_opt.analysis.classify import classify_intent


def main():
    parser = argparse.ArgumentParser(description="Analyze 3D model geometry and classify intent.")
    parser.add_argument("mesh_path", help="Path to input STL or 3MF file")
    parser.add_argument("--out", "-o", help="Optional output JSON path")
    args = parser.parse_args()

    if not os.path.exists(args.mesh_path):
        print(f"Error: Mesh file not found: {args.mesh_path}", file=sys.stderr)
        sys.exit(1)

    mesh = trimesh.load(args.mesh_path, force="mesh")
    filename_hint = os.path.splitext(os.path.basename(args.mesh_path))[0]

    report = {
        "mesh_path": os.path.abspath(args.mesh_path),
        "vertices_count": len(mesh.vertices),
        "faces_count": len(mesh.faces),
        "bounding_box_mm": [round(float(x), 2) for x in mesh.extents],
        "thickness": compute_thickness_field(mesh),
        "features": detect_features(mesh),
        "sections": compute_cross_sections(mesh),
        "overhangs": analyze_overhangs(mesh),
        "classification": classify_intent(mesh, filename_hint=filename_hint)
    }

    if args.out:
        with open(args.out, "w", encoding="utf-8") as f:
            json.dump(report, f, indent=2, default=str)
        print(f"Analysis saved to {args.out}")
    else:
        print(json.dumps(report, indent=2, default=str))


if __name__ == "__main__":
    main()
