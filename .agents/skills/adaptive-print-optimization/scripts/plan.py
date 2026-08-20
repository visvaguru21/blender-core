import argparse
import json
import os
import sys

# Ensure repository root is in sys.path
REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "../../../.."))
if REPO_ROOT not in sys.path:
    sys.path.insert(0, REPO_ROOT)

import trimesh

from tools.print_opt.analysis.classify import classify_intent
from tools.print_opt.orientation.optimize import score_orientations
from tools.print_opt.zoning.segment import segment_zones
from tools.print_opt.strategy.synthesize import synthesize_strategy


def main():
    parser = argparse.ArgumentParser(description="Generate optimization plan for 3D model.")
    parser.add_argument("mesh_path", help="Path to input STL or 3MF file")
    parser.add_argument("--profile", "-p", help="Optimization profile (functional-structural, decorative-display, etc.)")
    parser.add_argument("--out", "-o", help="Optional output JSON path")
    args = parser.parse_args()

    if not os.path.exists(args.mesh_path):
        print(f"Error: Mesh file not found: {args.mesh_path}", file=sys.stderr)
        sys.exit(1)

    mesh = trimesh.load(args.mesh_path, force="mesh")
    base_name = os.path.splitext(os.path.basename(args.mesh_path))[0]

    classification = classify_intent(mesh, filename_hint=base_name)
    profile = args.profile or classification["profile_suggested"]

    orientation = score_orientations(mesh, intent_profile=profile)
    zoning = segment_zones(mesh)
    plan = synthesize_strategy(zones=zoning["zones"], profile=profile)

    plan["classification"] = classification
    plan["orientation"] = orientation

    if args.out:
        with open(args.out, "w", encoding="utf-8") as f:
            json.dump(plan, f, indent=2, default=str)
        print(f"Plan saved to {args.out}")
    else:
        print(json.dumps(plan, indent=2, default=str))


if __name__ == "__main__":
    main()
