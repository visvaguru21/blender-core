#!/usr/bin/env python3
"""
smart_remesh_ops.py - Headless Blender script for executing Smart Remesh operations.

Invoked via:
  blender --background --python-exit-code 1 --python scripts/blender/smart_remesh_ops.py -- <arguments>
"""

import sys
import os
import json
import argparse
import time
import importlib

try:
    import bpy
    import addon_utils
except ImportError:
    print("Error: This script must be run inside Blender.", file=sys.stderr)
    sys.exit(1)


def parse_args():
    argv = sys.argv
    if "--" in argv:
        argv = argv[argv.index("--") + 1:]
    else:
        argv = []

    parser = argparse.ArgumentParser(description="Smart Remesh Blender Pipeline")
    parser.add_argument("--input", help="Input file (.stl, .obj, .ply, .blend)")
    parser.add_argument("--output", help="Output file (.stl, .obj, .ply, .blend, .3mf)")
    parser.add_argument("--probe-extension", action="store_true",
                        help="Report whether this Blender can load Smart Remesh and exit")
    parser.add_argument("--object-name", default=None, help="Name of object to remesh (defaults to active/first mesh)")
    parser.add_argument("--mode", choices=["organic", "hardsurface", "loopdrop", "clean"], default="organic",
                        help="Remeshing mode")
    
    # Organic options
    parser.add_argument("--faces", type=int, default=2000, help="Target face count for organic remesh")
    parser.add_argument("--edge-length", type=float, default=None, help="Target edge length in scene units")
    parser.add_argument("--crease-angle", type=float, default=None, help="Crease angle override in degrees")
    parser.add_argument("--no-auto-crease", action="store_true", help="Disable automatic crease detection")
    parser.add_argument("--no-auto-calibrate", action="store_true", help="Disable target face calibration")
    parser.add_argument("--no-auto-search", action="store_true", help="Disable multi-candidate parameter search")
    parser.add_argument("--dominant", action="store_true", help="Allow tri/quad dominant instead of pure quads")

    # Loop drop options
    parser.add_argument("--flat-below", type=float, default=1.0, help="Angle threshold for loop drop (degrees)")
    parser.add_argument("--drop-every", type=int, default=0, help="Remove every Nth loop (0 = off)")
    parser.add_argument("--axis", choices=["all", "x", "y", "z"], default="all", help="Axis filter for loop drop")

    # Clean options
    parser.add_argument("--clean-amount", type=float, default=100.0, help="Percentage to clean between lines (0-100)")

    # General / output options
    parser.add_argument("--refit-circles", action="store_true", default=True, help="Refit circular holes on hardsurface")
    parser.add_argument("--json-out", default=None, help="Path to write JSON execution summary")

    return parser.parse_args(argv)


def compute_mesh_stats(obj):
    """Compute topology and geometric metrics for a mesh object."""
    if not obj or obj.type != "MESH":
        return {}

    mesh = obj.data
    verts_count = len(mesh.vertices)
    faces_count = len(mesh.polygons)
    edges_count = len(mesh.edges)

    # Face composition
    quads = 0
    tris = 0
    ngons = 0
    for p in mesh.polygons:
        nv = len(p.vertices)
        if nv == 4:
            quads += 1
        elif nv == 3:
            tris += 1
        elif nv > 4:
            ngons += 1

    # Boundary and manifold edges using bmesh
    import bmesh
    bm = bmesh.new()
    bm.from_mesh(mesh)
    boundary_edges = sum(1 for e in bm.edges if e.is_boundary)
    nonmanifold_edges = sum(1 for e in bm.edges if not e.is_manifold)
    bm.free()

    dims = [round(d, 4) for d in obj.dimensions]

    return {
        "vertices": verts_count,
        "edges": edges_count,
        "faces": faces_count,
        "quads": quads,
        "tris": tris,
        "ngons": ngons,
        "quad_ratio": round(quads / max(1, faces_count), 4),
        "boundary_edges": boundary_edges,
        "nonmanifold_edges": nonmanifold_edges,
        "is_watertight": boundary_edges == 0,
        "dimensions": dims,
    }


def _extension_candidates():
    """Return known and discovered Smart Remesh module IDs for this Blender."""
    candidates = ["bl_ext.user_default.smart_remesh", "smart_remesh"]
    for module in addon_utils.modules():
        module_id = getattr(module, "__name__", "")
        info = getattr(module, "bl_info", {}) or {}
        if module_id.endswith(".smart_remesh") or info.get("name") == "Smart Remesh":
            candidates.append(module_id)
    return list(dict.fromkeys(candidates))


def ensure_extension():
    """Enable Smart Remesh and return its importable module ID.

    Blender extension repositories vary by provider, so filesystem presence is
    not sufficient evidence that the selected Blender binary can load one.
    """
    failures = []
    for module_id in _extension_candidates():
        try:
            addon_utils.enable(module_id, default_set=False)
            _loaded, enabled = addon_utils.check(module_id)
            if enabled:
                return module_id
        except Exception as exc:
            failures.append(f"{module_id}: {exc}")
    detail = "; ".join(failures) or "no compatible Smart Remesh module discovered"
    raise RuntimeError(f"smart_remesh extension could not be enabled in Blender ({detail}).")


def load_input_file(filepath):
    """Load an input geometry or scene file."""
    ext = os.path.splitext(filepath)[1].lower()
    if ext == ".blend":
        bpy.ops.wm.open_mainfile(filepath=filepath)
        return
    
    bpy.ops.wm.read_homefile(use_empty=True)
    
    if ext == ".stl":
        bpy.ops.wm.stl_import(filepath=filepath)
    elif ext == ".obj":
        bpy.ops.wm.obj_import(filepath=filepath)
    elif ext == ".ply":
        bpy.ops.wm.ply_import(filepath=filepath)
    else:
        raise ValueError(f"Unsupported input file format: {ext}")


def export_output_file(obj, filepath):
    """Export the active mesh object to specified file format."""
    for o in bpy.context.scene.objects:
        o.select_set(False)
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj

    ext = os.path.splitext(filepath)[1].lower()
    os.makedirs(os.path.dirname(os.path.abspath(filepath)), exist_ok=True)

    if ext == ".blend":
        bpy.ops.wm.save_as_mainfile(filepath=filepath)
    elif ext == ".stl":
        bpy.ops.wm.stl_export(filepath=filepath, export_selected_objects=True)
    elif ext == ".obj":
        bpy.ops.wm.obj_export(filepath=filepath, export_selected_objects=True)
    elif ext == ".ply":
        bpy.ops.wm.ply_export(filepath=filepath, export_selected_objects=True)
    elif ext == ".3mf":
        if hasattr(bpy.ops.wm, "threemf_export"):
            bpy.ops.wm.threemf_export(filepath=filepath, export_selected_objects=True)
        else:
            stl_fallback = filepath[:-4] + ".stl"
            bpy.ops.wm.stl_export(filepath=stl_fallback, export_selected_objects=True)
            filepath = stl_fallback
    else:
        raise ValueError(f"Unsupported output format: {ext}")

    return filepath


def main():
    args = parse_args()
    t0 = time.perf_counter()

    if args.probe_extension:
        try:
            extension_id = ensure_extension()
        except RuntimeError as exc:
            print(f"__SMART_REMESH_PROBE__={json.dumps({'available': False, 'reason': str(exc)})}")
            return
        print(f"__SMART_REMESH_PROBE__={json.dumps({'available': True, 'module_id': extension_id})}")
        return

    if not args.input or not args.output:
        raise ValueError("--input and --output are required unless --probe-extension is used.")
    extension_id = ensure_extension()

    # Load input
    load_input_file(args.input)

    # Locate target object
    if args.object_name:
        obj = bpy.data.objects.get(args.object_name)
    else:
        mesh_objs = [o for o in bpy.context.scene.objects if o.type == "MESH"]
        obj = mesh_objs[0] if mesh_objs else None

    if not obj or obj.type != "MESH":
        print(f"Error: No valid mesh object found to remesh in {args.input}.", file=sys.stderr)
        sys.exit(1)

    for o in bpy.context.scene.objects:
        o.select_set(False)
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj

    before_stats = compute_mesh_stats(obj)
    print(f"[smart_remesh] Input '{obj.name}': {before_stats['vertices']} verts, "
          f"{before_stats['faces']} faces ({before_stats['quads']} quads, {before_stats['tris']} tris, {before_stats['ngons']} ngons)")

    sc = bpy.context.scene
    res_obj = obj

    if args.mode == "organic":
        st = sc.quadremesh
        if args.edge_length is not None:
            st.mode = "EDGE"
            st.target_edge = args.edge_length
        else:
            st.mode = "FACES"
            st.target_faces = args.faces

        st.auto_crease = not args.no_auto_crease
        st.auto_calibrate = not args.no_auto_calibrate
        st.auto_search = not args.no_auto_search
        st.pure_quad = not args.dominant
        if args.crease_angle is not None:
            st.feature_angle = args.crease_angle

        print(f"[smart_remesh] Running Organic Quad Remesh (target_faces={st.target_faces}, pure_quad={st.pure_quad})...")
        res = bpy.ops.mesh.quadremesh_run()
        if res != {"FINISHED"}:
            print(f"Error: quadremesh_run returned {res}", file=sys.stderr)
            sys.exit(1)
        res_obj = bpy.context.active_object

    elif args.mode == "hardsurface":
        st = sc.quadremesh_lines
        st.source = obj.name
        st.auto_thresholds = True
        st.refit_circles = args.refit_circles
        st.hs_replace = False

        print(f"[smart_remesh] Running Hardsurface Panels Rebuild...")
        res = bpy.ops.mesh.quadremesh_panels_build()
        if res != {"FINISHED"}:
            print(f"Error: quadremesh_panels_build returned {res}", file=sys.stderr)
            sys.exit(1)
        res_obj = bpy.context.active_object

    elif args.mode == "loopdrop":
        import bmesh
        PZ = importlib.import_module(f"{extension_id}.core.panelize")

        print(f"[smart_remesh] Running Loop Drop (flat_below={args.flat_below} deg, axis={args.axis})...")
        dup_obj = obj.copy()
        dup_obj.data = obj.data.copy()
        dup_obj.name = f"{obj.name}_LoopDrop"
        bpy.context.collection.objects.link(dup_obj)

        bm = bmesh.new()
        bm.from_mesh(dup_obj.data)
        axes = (True, True, True) if args.axis == "all" else (args.axis == "x", args.axis == "y", args.axis == "z")
        dropped, part = PZ.drop_loops(bm, tol_deg=args.flat_below, keep_marked=True, sag_pct=0.0, axes=axes)
        print(f"[smart_remesh] Dropped {dropped} loops.")
        bm.to_mesh(dup_obj.data)
        bm.free()
        dup_obj.data.update()
        res_obj = dup_obj

    elif args.mode == "clean":
        import bmesh
        PZ = importlib.import_module(f"{extension_id}.core.panelize")

        print(f"[smart_remesh] Running Planar Clean (merge flat regions)...")
        dup_obj = obj.copy()
        dup_obj.data = obj.data.copy()
        dup_obj.name = f"{obj.name}_Cleaned"
        bpy.context.collection.objects.link(dup_obj)

        bm = bmesh.new()
        bm.from_mesh(dup_obj.data)
        PZ.merge_flat(bm, bm.faces, angle_deg=args.flat_below)
        PZ.polish_verts(bm)
        bm.to_mesh(dup_obj.data)
        bm.free()
        dup_obj.data.update()
        res_obj = dup_obj

    after_stats = compute_mesh_stats(res_obj)
    elapsed = time.perf_counter() - t0

    print(f"[smart_remesh] Output '{res_obj.name}': {after_stats['vertices']} verts, "
          f"{after_stats['faces']} faces ({after_stats['quads']} quads, {after_stats['tris']} tris, {after_stats['ngons']} ngons) in {elapsed:.2f}s")

    actual_out = export_output_file(res_obj, args.output)
    print(f"[smart_remesh] Successfully exported result to: {actual_out}")

    summary = {
        "mode": args.mode,
        "input_path": args.input,
        "output_path": actual_out,
        "elapsed_seconds": round(elapsed, 3),
        "before": before_stats,
        "after": after_stats,
        "reduction": {
            "vertices_pct": round(100.0 * (1.0 - after_stats["vertices"] / max(1, before_stats["vertices"])), 2),
            "faces_pct": round(100.0 * (1.0 - after_stats["faces"] / max(1, before_stats["faces"])), 2),
        }
    }

    if args.json_out:
        with open(args.json_out, "w") as f:
            json.dump(summary, f, indent=2)
        print(f"[smart_remesh] Wrote execution summary to: {args.json_out}")

    print(f"__SMART_REMESH_RESULT__={json.dumps(summary)}")


if __name__ == "__main__":
    main()
