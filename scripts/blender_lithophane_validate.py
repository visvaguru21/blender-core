#!/usr/bin/env python3
"""Headless Blender worker: build, audit, save, and emit evaluated mesh arrays."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys

import numpy as np


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--repo-root", required=True)
    parser.add_argument("--mesh", required=True)
    parser.add_argument("--spec", required=True)
    parser.add_argument("--output-dir", required=True)
    args = parser.parse_args(sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else None)

    repo_root = Path(args.repo_root).resolve()
    sys.path.insert(0, str(repo_root))
    sys.path.insert(0, str(repo_root / "src"))

    import bpy
    from blender_core.lithophane import (
        LithophaneSpec,
        audit_lithophane_evaluated_geometry,
        build_lithophane_in_blender,
    )

    output_dir = Path(args.output_dir).resolve()
    output_dir.mkdir(parents=True, exist_ok=True)
    spec = LithophaneSpec.from_dict(json.loads(Path(args.spec).read_text(encoding="utf-8")))
    mesh_data = np.load(args.mesh)
    obj = build_lithophane_in_blender(mesh_data["vertices"], mesh_data["faces"], spec)
    if spec.lamp_adapter_id is not None:
        from blender_core.lithophane.lamp_adapter import attach_lamp_adapter

        adapter_report = attach_lamp_adapter(obj, spec)
        (output_dir / "lamp_adapter_audit.json").write_text(
            json.dumps(adapter_report, indent=2), encoding="utf-8"
        )
        if adapter_report.get("status") != "PASS":
            print("LAMP_ADAPTER_AUDIT:" + json.dumps(adapter_report))
            return 2
    report = audit_lithophane_evaluated_geometry(obj)
    (output_dir / "blender_geometry_audit.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    if report["status"] != "PASS":
        print("BLENDER_AUDIT:" + json.dumps(report))
        return 2

    depsgraph = bpy.context.evaluated_depsgraph_get()
    evaluated = obj.evaluated_get(depsgraph)
    mesh = evaluated.to_mesh()
    try:
        world = evaluated.matrix_world
        vertices = np.asarray([tuple(world @ vertex.co) for vertex in mesh.vertices], dtype=np.float64)
        faces = np.asarray([tuple(poly.vertices) for poly in mesh.polygons], dtype=np.int32)
        if faces.ndim != 2 or faces.shape[1] != 3:
            raise RuntimeError("Evaluated Blender mesh contains non-triangular faces")
        np.savez_compressed(output_dir / "blender_evaluated_mesh.npz", vertices=vertices, faces=faces)
    finally:
        evaluated.to_mesh_clear()

    bpy.ops.wm.save_as_mainfile(filepath=str(output_dir / "lithophane_checked.blend"))
    print("BLENDER_AUDIT:" + json.dumps(report))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
