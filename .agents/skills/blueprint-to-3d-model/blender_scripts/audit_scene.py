"""Audit evaluated mesh geometry, without altering the source scene."""

import argparse
import json
import math
from pathlib import Path
import sys

import bmesh
import bpy


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--collection", required=True)
    parser.add_argument("--output", required=True)
    args = parser.parse_args(sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else [])
    collection = bpy.data.collections.get(args.collection)
    if collection is None:
        raise ValueError(f"Collection not found: {args.collection}")
    output = Path(args.output).expanduser().resolve()
    if output.exists():
        raise FileExistsError(f"Refusing to overwrite audit: {output}")
    factor = bpy.context.scene.unit_settings.scale_length * 1000.0
    if not math.isfinite(factor) or factor <= 0:
        raise ValueError("Scene scale must be finite and positive")
    depsgraph = bpy.context.evaluated_depsgraph_get()
    results = []
    for obj in sorted(collection.all_objects, key=lambda item: item.name):
        if obj.type != "MESH":
            continue
        if obj.name not in bpy.context.scene.objects:
            raise ValueError(f"Object is not in the active scene: {obj.name}")
        evaluated = obj.evaluated_get(depsgraph)
        mesh = evaluated.to_mesh()
        bm = bmesh.new()
        try:
            bm.from_mesh(mesh)
            bm.transform(evaluated.matrix_world)
            bm.normal_update()
            coords = [tuple(v.co * factor) for v in bm.verts]
            finite = all(math.isfinite(value) for point in coords for value in point)
            dimensions = ([max(p[i] for p in coords) - min(p[i] for p in coords)
                           for i in range(3)] if coords and finite else None)
            non_manifold = sum(not edge.is_manifold for edge in bm.edges)
            boundary = sum(edge.is_boundary for edge in bm.edges)
            inconsistent = sum(edge.is_manifold and not edge.is_contiguous for edge in bm.edges)
            degenerate = sum(face.calc_area() * factor ** 2 <= 1e-12 for face in bm.faces)
            volume = bm.calc_volume(signed=True) * factor ** 3 if finite else None
            passed = bool(bm.faces) and finite and not (non_manifold or inconsistent or degenerate)
            passed = passed and volume is not None and math.isfinite(volume) and volume > 0
            results.append({"name": obj.name, "status": "PASS" if passed else "FAIL",
                            "evaluated": True, "vertex_count": len(bm.verts),
                            "face_count": len(bm.faces), "dimensions_mm": dimensions,
                            "finite_coordinates": finite, "non_manifold_edges": non_manifold,
                            "boundary_edges": boundary, "inconsistent_edges": inconsistent,
                            "degenerate_faces": degenerate,
                            "signed_volume_mm3": volume if volume is not None and math.isfinite(volume) else None})
        finally:
            bm.free()
            evaluated.to_mesh_clear()
    passed = bool(results) and all(item["status"] == "PASS" for item in results)
    report = {"status": "PASS" if passed else "FAIL", "collection": args.collection,
              "scene_scale_length": bpy.context.scene.unit_settings.scale_length,
              "scene_objects_audited": results,
              "not_checked": ["self_intersections", "wall_thickness", "feature_fidelity",
                              "instances_and_non_mesh_objects", "mechanical_strength"]}
    output.parent.mkdir(parents=True, exist_ok=True)
    with output.open("x", encoding="utf-8") as stream:
        json.dump(report, stream, indent=2, allow_nan=False)
    print(json.dumps(report, allow_nan=False))
    if not passed:
        raise RuntimeError(f"Geometry audit failed; see {output}")


if __name__ == "__main__":
    main()
