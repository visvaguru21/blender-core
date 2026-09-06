"""Render fitted orthographic evidence views in a temporary isolated scene."""

import argparse
import json
import math
from pathlib import Path
import sys

import bpy
from mathutils import Vector


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--collection", required=True)
    parser.add_argument("--outdir", required=True)
    parser.add_argument("--resolution", type=int, default=512)
    args = parser.parse_args(sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else [])
    source = bpy.data.collections.get(args.collection)
    if source is None:
        raise ValueError(f"Collection not found: {args.collection}")
    if not 64 <= args.resolution <= 4096:
        raise ValueError("Resolution must be between 64 and 4096")
    outdir = Path(args.outdir).expanduser().resolve()
    views = {"front": (0, -1, 0), "right": (1, 0, 0),
             "top": (0, 0, 1), "isometric": (1, -1, 1)}
    for name in views:
        if (outdir / f"{name}.png").exists():
            raise FileExistsError(f"Refusing to overwrite view: {name}")
    depsgraph = bpy.context.evaluated_depsgraph_get()
    scene = bpy.data.scenes.new("EvidenceViews")
    objects, meshes, cameras = [], [], []
    try:
        points = []
        for obj in source.all_objects:
            if obj.type != "MESH":
                continue
            if obj.name not in bpy.context.scene.objects:
                raise ValueError(f"Object is not in the active scene: {obj.name}")
            evaluated = obj.evaluated_get(depsgraph)
            mesh = bpy.data.meshes.new_from_object(evaluated, depsgraph=depsgraph)
            meshes.append(mesh)
            copy = bpy.data.objects.new(obj.name + "_evidence", mesh)
            objects.append(copy)
            scene.collection.objects.link(copy)
            copy.matrix_world = evaluated.matrix_world.copy()
            points.extend(copy.matrix_world @ vertex.co for vertex in mesh.vertices)
        if not points or not all(math.isfinite(v) for p in points for v in p):
            raise ValueError("No finite mesh geometry to render")
        lower = Vector(tuple(min(p[i] for p in points) for i in range(3)))
        upper = Vector(tuple(max(p[i] for p in points) for i in range(3)))
        center = (lower + upper) / 2
        diagonal = (upper - lower).length
        if diagonal <= 0:
            raise ValueError("Cannot frame zero-size geometry")

        scene.render.engine = "BLENDER_WORKBENCH"
        scene.render.resolution_x = scene.render.resolution_y = args.resolution
        scene.render.resolution_percentage = 100
        scene.render.image_settings.file_format = "PNG"
        scene.display.shading.light = "STUDIO"
        scene.display.shading.color_type = "SINGLE"
        scene.display.shading.single_color = (0.65, 0.65, 0.65)
        scene.display.shading.background_type = "WORLD"
        world = bpy.data.worlds.new("EvidenceWorld")
        scene.world = world
        world.color = (0.08, 0.08, 0.08)
        data = bpy.data.cameras.new("EvidenceCamera")
        cameras.append(data)
        camera = bpy.data.objects.new("EvidenceCamera", data)
        objects.append(camera)
        scene.collection.objects.link(camera)
        scene.camera = camera
        data.type = "ORTHO"
        data.ortho_scale = diagonal * 1.15
        data.clip_start = max(diagonal * 0.001, 0.000001)
        data.clip_end = diagonal * 10
        outdir.mkdir(parents=True, exist_ok=True)
        outputs = []
        for name, direction in views.items():
            camera.location = center + Vector(direction).normalized() * diagonal * 2
            camera.rotation_euler = (center - camera.location).to_track_quat("-Z", "Y").to_euler()
            path = outdir / f"{name}.png"
            scene.render.filepath = str(path)
            result = bpy.ops.render.render(write_still=True, scene=scene.name)
            if "FINISHED" not in result or not path.is_file() or path.stat().st_size == 0:
                raise RuntimeError(f"Render failed: {name}")
            outputs.append(str(path))
        print(json.dumps({"status": "PASS", "views": outputs,
                          "front_direction": "camera on -Y looking toward +Y"}))
    finally:
        world = scene.world
        bpy.data.scenes.remove(scene)
        for obj in objects:
            bpy.data.objects.remove(obj, do_unlink=True)
        for mesh in meshes:
            bpy.data.meshes.remove(mesh)
        for camera in cameras:
            bpy.data.cameras.remove(camera)
        if world is not None:
            bpy.data.worlds.remove(world)


if __name__ == "__main__":
    main()
