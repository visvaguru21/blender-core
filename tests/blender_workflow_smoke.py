"""Real Blender integration fixture; run through test_skill_workflow.py."""

import json
from pathlib import Path
import runpy
import sys

import bpy


ROOT = Path(__file__).resolve().parents[1]
HELPERS = ROOT / ".agents/skills/blueprint-to-3d-model/blender_scripts"
OUT = Path(sys.argv[sys.argv.index("--") + 1])


def helper(name, *args):
    previous = sys.argv
    try:
        sys.argv = [name, "--", *map(str, args)]
        runpy.run_path(str(HELPERS / name), run_name="__main__")
    finally:
        sys.argv = previous


def main():
    print("BLENDER_WORKFLOW_STAGE=scene_setup", flush=True)
    scene = bpy.context.scene
    scene.unit_settings.system = "METRIC"
    scene.unit_settings.scale_length = 0.001
    collection = bpy.data.collections.new("Task")
    scene.collection.children.link(collection)
    bpy.ops.mesh.primitive_cube_add(size=20)
    cube = bpy.context.object
    for owner in list(cube.users_collection):
        owner.objects.unlink(cube)
    collection.objects.link(cube)
    modifier = cube.modifiers.new("EvaluatedArray", "ARRAY")
    modifier.count = 2
    modifier.relative_offset_displace = (1.5, 0, 0)
    bpy.context.view_layer.update()

    print("BLENDER_WORKFLOW_STAGE=audit", flush=True)
    helper("audit_scene.py", "--collection", "Task", "--output", OUT / "audit.json")
    report = json.loads((OUT / "audit.json").read_text())
    audited = report["scene_objects_audited"][0]
    assert report["status"] == "PASS"
    assert all(abs(a - b) < 0.01 for a, b in zip(audited["dimensions_mm"], (50, 20, 20)))
    assert abs(audited["signed_volume_mm3"] - 16000) < 0.1
    assert len(cube.data.vertices) == 8 and len(cube.modifiers) == 1

    empty = bpy.data.collections.new("Empty")
    scene.collection.children.link(empty)
    try:
        helper("audit_scene.py", "--collection", "Empty", "--output", OUT / "empty.json")
    except RuntimeError:
        pass
    else:
        raise AssertionError("Empty collection incorrectly passed audit")
    assert json.loads((OUT / "empty.json").read_text())["status"] == "FAIL"

    bpy.ops.mesh.primitive_plane_add(size=10)
    plane = bpy.context.object
    for owner in list(plane.users_collection):
        owner.objects.unlink(plane)
    empty.objects.link(plane)
    try:
        helper("audit_scene.py", "--collection", "Empty", "--output", OUT / "open.json")
    except RuntimeError:
        pass
    else:
        raise AssertionError("Open mesh incorrectly passed audit")

    print("BLENDER_WORKFLOW_STAGE=checkpoint", flush=True)
    original = OUT / "original.blend"
    bpy.ops.wm.save_as_mainfile(filepath=str(original))
    original_bytes = original.read_bytes()
    helper("checkpoint.py", "--outdir", OUT / "checkpoints")
    helper("checkpoint.py", "--outdir", OUT / "checkpoints")
    assert len(list((OUT / "checkpoints").glob("*.blend"))) == 2
    assert bpy.data.filepath == str(original) and original.read_bytes() == original_bytes

    print("BLENDER_WORKFLOW_STAGE=export_import", flush=True)
    for obj in bpy.context.selected_objects:
        obj.select_set(False)
    cube.select_set(True)
    bpy.context.view_layer.objects.active = cube
    stl = OUT / "known.stl"
    bpy.ops.wm.stl_export(filepath=str(stl), export_selected_objects=True,
                          global_scale=1.0, use_scene_unit=False, apply_modifiers=True)
    before = set(bpy.data.objects)
    helper("import_asset.py", stl, "--scale", "1", "--collection", "Imported")
    imported = set(bpy.data.objects) - before
    assert len(imported) == 1
    obj = imported.pop()
    assert all(abs(a - b) < 0.01 for a, b in zip(obj.dimensions, (50, 20, 20)))
    assert bpy.context.view_layer.objects.active == cube
    assert set(bpy.context.selected_objects) == {cube}
    assert abs(scene.unit_settings.scale_length - 0.001) < 1e-8
    helper("import_asset.py", stl, "--scale", "0.5", "--collection", "HalfScale")
    half = list(bpy.data.collections["HalfScale"].objects)[0]
    assert all(abs(a - b) < 0.01 for a, b in zip(half.dimensions, (25, 10, 10)))

    unsupported = OUT / "unsupported.3mf"
    unsupported.write_bytes(b"not a supported import")
    try:
        helper("import_asset.py", unsupported, "--scale", "1", "--collection", "Invalid")
    except ValueError:
        pass
    else:
        raise AssertionError("Unsupported import did not fail")
    assert bpy.data.collections.get("Invalid") is None

    print("BLENDER_WORKFLOW_STAGE=render", flush=True)
    state = (scene.camera, scene.render.engine, scene.render.filepath,
             scene.render.resolution_x, scene.render.resolution_y)
    counts = tuple(len(items) for items in (bpy.data.objects, bpy.data.meshes,
                                           bpy.data.scenes, bpy.data.cameras, bpy.data.worlds))
    helper("render_matrix.py", "--collection", "Task", "--outdir", OUT / "views",
           "--resolution", "128")
    assert state == (scene.camera, scene.render.engine, scene.render.filepath,
                     scene.render.resolution_x, scene.render.resolution_y)
    assert counts == tuple(len(items) for items in (bpy.data.objects, bpy.data.meshes,
                                                   bpy.data.scenes, bpy.data.cameras, bpy.data.worlds))
    for name in ("front", "right", "top", "isometric"):
        path = OUT / "views" / f"{name}.png"
        assert path.read_bytes().startswith(b"\x89PNG")
        image = bpy.data.images.load(str(path), check_existing=False)
        try:
            pixels = list(image.pixels)
            colors = {tuple(round(v, 2) for v in pixels[i:i + 3])
                      for i in range(0, len(pixels), 4)}
            assert len(colors) > 2, f"Blank evidence view: {name}"
        finally:
            bpy.data.images.remove(image)
    print("BLENDER_WORKFLOW_SMOKE_PASS")


if __name__ == "__main__":
    main()
