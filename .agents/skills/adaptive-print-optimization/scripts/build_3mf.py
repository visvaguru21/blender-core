import argparse
import json
import os
import sys

# Ensure repository root is in sys.path
REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "../../../.."))
if REPO_ROOT not in sys.path:
    sys.path.insert(0, REPO_ROOT)

import trimesh

from tools.print_opt.modifiers.shapes import generate_modifier_mesh
from tools.print_opt.modifiers.validate import validate_plan_and_modifiers
from tools.print_opt.bambu.write_3mf import Bambu3MFWriter


def main():
    parser = argparse.ArgumentParser(description="Assemble 3MF project files from optimization plan.")
    parser.add_argument("mesh_path", help="Path to input STL or 3MF file")
    parser.add_argument("plan_json", help="Path to optimization_plan.json")
    parser.add_argument("--outdir", "-o", required=True, help="Directory to save 3MF files")
    args = parser.parse_args()

    if not os.path.exists(args.mesh_path) or not os.path.exists(args.plan_json):
        print("Error: Input files not found", file=sys.stderr)
        sys.exit(1)

    os.makedirs(args.outdir, exist_ok=True)
    mesh = trimesh.load(args.mesh_path, force="mesh")
    base_name = os.path.splitext(os.path.basename(args.mesh_path))[0]

    with open(args.plan_json, "r", encoding="utf-8") as f:
        plan = json.load(f)

    # Synthesize modifier meshes
    modifiers = []
    for mod_spec in plan.get("modifiers", []):
        mod_mesh = generate_modifier_mesh(mod_spec, parent_mesh=mesh)
        modifiers.append({
            "id": mod_spec["id"],
            "name": mod_spec["id"],
            "mesh": mod_mesh,
            "params": mod_spec.get("params", {}),
            "type": mod_spec.get("type", "modifier_part"),
            "rationale": mod_spec.get("rationale", "")
        })

    # Validate gates
    val_report = validate_plan_and_modifiers(mesh, modifiers)
    if val_report["status"] != "PASS":
        print(f"Validation failed with {val_report['failures_count']} failure(s):", file=sys.stderr)
        for g in val_report["gates"]:
            if g["status"] == "FAIL":
                print(f"  - [{g['gate_id']}] {g['check']}: {g.get('detail', '')}", file=sys.stderr)
        sys.exit(1)

    writer = Bambu3MFWriter()
    
    # 1. Baseline 3MF
    baseline_path = os.path.join(args.outdir, "baseline.3mf")
    writer.write_project_3mf(baseline_path, mesh, modifiers=[], object_name=base_name)

    # 2. Optimized 3MF
    optimized_path = os.path.join(args.outdir, "optimized.3mf")
    writer.write_project_3mf(
        optimized_path,
        mesh,
        modifiers=modifiers,
        height_ranges=plan.get("height_ranges", []),
        global_overrides=plan.get("global_overrides", {}),
        object_name=base_name
    )

    print(json.dumps({
        "status": "PASS",
        "baseline_3mf": os.path.abspath(baseline_path),
        "optimized_3mf": os.path.abspath(optimized_path),
        "modifiers_count": len(modifiers)
    }, indent=2))


if __name__ == "__main__":
    main()
