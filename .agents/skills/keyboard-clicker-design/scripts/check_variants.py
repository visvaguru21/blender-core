"""Run with Blender --python; disposable scene tests, no .blend writes or rendering."""

import json
from pathlib import Path
import sys

import bpy

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from build_clicker import OWNER, build_scene

CASES = {
    "minimum": {"presets": ["pebble"], "rows": 1, "columns": 1,
                "outline": "pill", "pitch_mm": 19, "body_span_mm": 28,
                "cutout_mm": 13.7, "plate_mm": 1.2, "relief_mm": 16,
                "height_mm": 11.5, "floor_mm": 1.2, "keyring": False,
                "ring_hole_mm": 3, "ring_wall_mm": 2,
                "coupon_offsets_mm": [-0.3, 0, 0.3], "preview_hardware": False},
    "maximum": {"presets": ["cat"], "rows": 3, "columns": 3,
                "outline": "cat", "pitch_mm": 24, "body_span_mm": 40,
                "cutout_mm": 14.5, "plate_mm": 1.8, "relief_mm": 18,
                "height_mm": 18, "floor_mm": 3, "keyring": True,
                "ring_hole_mm": 6, "ring_wall_mm": 4,
                "coupon_offsets_mm": [-0.3, 0, 0.3], "preview_hardware": False},
    "coupled": {"presets": ["duo"], "rows": 2, "columns": 3,
                "outline": "rounded", "pitch_mm": 20, "relief_mm": 18,
                "height_mm": 11.5, "floor_mm": 2, "plate_mm": 1.5,
                "coupons": False, "preview_hardware": False},
}


def remove_test_scene():
    scene = bpy.data.scenes[OWNER]
    root = bpy.data.collections[OWNER]
    for obj in list(root.all_objects):
        bpy.data.objects.remove(obj, do_unlink=True)
    for collection in list(root.children):
        bpy.data.collections.remove(collection)
    bpy.data.collections.remove(root)
    bpy.data.scenes.remove(scene)


def main():
    target = Path(sys.argv[sys.argv.index("--")+1]).resolve()
    prior_scene = bpy.context.scene
    sentinel = bpy.data.objects.new("unrelated.user.object", None)
    prior_scene.collection.objects.link(sentinel)
    for name, spec in CASES.items():
        manifest = build_scene(spec, target/name)
        assert bpy.context.scene == prior_scene
        assert sentinel.name in bpy.data.objects
        assert not bpy.data.collections[OWNER+".DISPLAY_ONLY"].objects
        assert len(manifest["exports"]) == 1+(len(spec.get("coupon_offsets_mm", [])) if spec.get("coupons", True) else 0)
        try:
            build_scene(spec, target/name)
        except FileExistsError:
            pass
        else:
            raise AssertionError("Must reject overwriting a nonempty output directory")
        remove_test_scene()
    print(json.dumps({"status": "VARIANTS_GENERATED", "cases": list(CASES)}))


if __name__ == "__main__":
    main()
