"""Import STL/OBJ with explicit coordinate scaling into a new task collection."""

import argparse
import json
import math
from pathlib import Path
import sys

import bpy
from mathutils import Matrix


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("asset_path")
    parser.add_argument("--scale", required=True, type=float,
                        help="Source numeric coordinates to scene coordinates")
    parser.add_argument("--collection", required=True, help="New task collection name")
    args = parser.parse_args(sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else [])
    path = Path(args.asset_path).expanduser().resolve()
    if not path.is_file():
        raise FileNotFoundError(path)
    if path.suffix.lower() not in {".stl", ".obj"}:
        raise ValueError("Only STL and OBJ are supported; verify other format importers separately")
    if not math.isfinite(args.scale) or args.scale <= 0:
        raise ValueError("--scale must be finite and positive")
    if not args.collection.strip() or bpy.data.collections.get(args.collection):
        raise ValueError("Choose a nonempty, unused task collection name")
    if bpy.context.mode != "OBJECT":
        raise RuntimeError("Import requires Object mode; do not change user edit state implicitly")

    before = set(bpy.data.objects)
    selected = list(bpy.context.selected_objects)
    active = bpy.context.view_layer.objects.active
    collection = None
    try:
        for obj in selected:
            obj.select_set(False)
        if path.suffix.lower() == ".stl":
            result = bpy.ops.wm.stl_import(filepath=str(path), global_scale=1.0,
                                           use_scene_unit=False)
        else:
            result = bpy.ops.wm.obj_import(filepath=str(path), global_scale=1.0)
        imported = set(bpy.data.objects) - before
        if "FINISHED" not in result or not imported:
            raise RuntimeError("Importer produced no objects")
        collection = bpy.data.collections.new(args.collection)
        bpy.context.scene.collection.children.link(collection)
        conversion = Matrix.Scale(args.scale, 4)
        for obj in imported:
            if obj.parent not in imported:
                obj.matrix_world = conversion @ obj.matrix_world
            for owner in list(obj.users_collection):
                owner.objects.unlink(obj)
            collection.objects.link(obj)
        bpy.context.view_layer.update()
        print(json.dumps({"status": "PASS", "path": str(path), "scale": args.scale,
                          "collection": collection.name,
                          "objects": sorted(obj.name for obj in imported)}))
    except Exception:
        for obj in set(bpy.data.objects) - before:
            bpy.data.objects.remove(obj, do_unlink=True)
        if collection is not None:
            bpy.data.collections.remove(collection)
        raise
    finally:
        for obj in list(bpy.context.selected_objects):
            obj.select_set(False)
        for obj in selected:
            obj.select_set(True)
        bpy.context.view_layer.objects.active = active


if __name__ == "__main__":
    main()
