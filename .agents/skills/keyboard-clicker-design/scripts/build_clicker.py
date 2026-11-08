"""Native Blender clicker starter. Run with Blender --python, or import via MCP."""

import argparse
import hashlib
import json
import math
from pathlib import Path
import sys

import bpy
from mathutils import Vector

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))
from clicker_spec import PRESETS, layout, validate_spec

OWNER = "KeyboardClickers"


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def material(name, color, roughness=0.32):
    mat = bpy.data.materials.new(OWNER + "." + name)
    mat.diffuse_color = color
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes.get("Principled BSDF")
    bsdf.inputs["Base Color"].default_value = color
    bsdf.inputs["Roughness"].default_value = roughness
    return mat


def assign_material(obj, mat):
    # Boolean operations may leave an empty slot at index zero.
    obj.data.materials.clear()
    obj.data.materials.append(mat)
    for face in obj.data.polygons:
        face.material_index = 0


def polygon_prism(name, points, bottom, top, collection):
    count = len(points)
    vertices = [(x, y, bottom) for x, y in points] + [(x, y, top) for x, y in points]
    faces = [tuple(reversed(range(count))), tuple(range(count, 2 * count))]
    faces += [(i, (i + 1) % count, (i + 1) % count + count, i + count) for i in range(count)]
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(vertices, [], faces)
    mesh.update()
    obj = bpy.data.objects.new(name, mesh)
    collection.objects.link(obj)
    return obj


def rounded(name, width, depth, bottom, top, radius, collection, cx=0, cy=0):
    points = []
    for x, y, start in [(width / 2 - radius, depth / 2 - radius, 0),
                        (-width / 2 + radius, depth / 2 - radius, 90),
                        (-width / 2 + radius, -depth / 2 + radius, 180),
                        (width / 2 - radius, -depth / 2 + radius, 270)]:
        for i in range(16):
            angle = math.radians(start + i * 90 / 16)
            points.append((cx + x + radius * math.cos(angle), cy + y + radius * math.sin(angle)))
    return polygon_prism(name, points, bottom, top, collection)


def box(name, width, depth, bottom, top, collection, cx=0, cy=0):
    return polygon_prism(name, [(cx-width/2, cy-depth/2), (cx+width/2, cy-depth/2),
                                (cx+width/2, cy+depth/2), (cx-width/2, cy+depth/2)],
                         bottom, top, collection)


def cylinder(name, radius, bottom, top, collection, cx=0, cy=0):
    return polygon_prism(name, [(cx + radius * math.cos(i * 2 * math.pi / 96),
                                 cy + radius * math.sin(i * 2 * math.pi / 96)) for i in range(96)],
                         bottom, top, collection)


def apply_modifier(obj, modifier):
    with bpy.context.temp_override(object=obj, active_object=obj,
                                   selected_objects=[obj], selected_editable_objects=[obj]):
        bpy.ops.object.modifier_apply(modifier=modifier.name)


def boolean(obj, cutter, operation="DIFFERENCE"):
    mod = obj.modifiers.new("Interface." + operation, "BOOLEAN")
    mod.operation = operation
    mod.solver = "EXACT"
    mod.object = cutter
    apply_modifier(obj, mod)
    mesh = cutter.data
    bpy.data.objects.remove(cutter, do_unlink=True)
    if mesh.users == 0:
        bpy.data.meshes.remove(mesh)


def bevel(obj, width):
    mod = obj.modifiers.new("Exterior edge softening", "BEVEL")
    mod.width = width
    mod.segments = 4
    apply_modifier(obj, mod)


def export_stl(obj, path):
    # Export a mesh copy at local XY origin, so presentation placement cannot
    # affect manufacturing coordinates. Only the intended solid is serialized.
    import struct
    mesh = obj.data.copy()
    mesh.calc_loop_triangles()
    with Path(path).open("xb") as stream:
        stream.write(b"Blender Core keyboard clicker; coordinates in mm".ljust(80, b"\0"))
        stream.write(struct.pack("<I", len(mesh.loop_triangles)))
        for tri in mesh.loop_triangles:
            coords = [mesh.vertices[i].co for i in tri.vertices]
            normal = (coords[1] - coords[0]).cross(coords[2] - coords[0]).normalized()
            stream.write(struct.pack("<12fH", *normal, *coords[0], *coords[1], *coords[2], 0))
    bpy.data.meshes.remove(mesh)


def build_housing(spec, name, collection):
    plan = layout(spec, name)
    width, depth, height = plan["width_mm"], plan["depth_mm"], spec["height_mm"]
    radius = min(width, depth) / 2 if plan["outline"] == "pill" else 6
    obj = rounded(name + ".housing", width, depth, 0, height, radius, collection)
    if plan["outline"] == "cat":
        for sign in (-1, 1):
            pts = [(width/2-13, depth/2-5), (width/2-1, depth/2-6),
                   (width/2-3, depth/2+9)]
            pts = [(sign*x, y) for x, y in pts]
            if sign == -1:
                pts.reverse()
            boolean(obj, polygon_prism("ear", pts, 0, height, collection), "UNION")
    bevel(obj, 0.8)
    ring = None
    if spec["keyring"]:
        ring_y = depth / 2 + 2.8
        ring_radius = spec["ring_hole_mm"] / 2 + spec["ring_wall_mm"]
        ring_height = 4.0
        ring_obj = cylinder("ring", ring_radius, 0, ring_height, collection, cy=ring_y)
        bevel(ring_obj, 0.3)
        boolean(obj, ring_obj, "UNION")
        boolean(obj, cylinder("ring.hole", spec["ring_hole_mm"] / 2, -0.1,
                              ring_height + 0.1, collection, cy=ring_y))
        ring = {"centre_mm": [0, ring_y], "diameter_mm": spec["ring_hole_mm"], "height_mm": ring_height}
    for x, y in plan["centres_mm"]:
        boolean(obj, box("clip.relief", spec["relief_mm"], spec["relief_mm"],
                         spec["floor_mm"], height-spec["plate_mm"], collection, x, y))
        boolean(obj, box("plate.opening", spec["cutout_mm"], spec["cutout_mm"],
                         height-spec["plate_mm"]-0.01, height+0.1, collection, x, y))
    obj["role"] = "print_housing"
    obj["fit_status"] = "PROVISIONAL_UNTIL_SWITCH_COUPON_TEST"
    return obj, {**plan, "ring": ring, "height_mm": height, "floor_mm": spec["floor_mm"],
                 "plate_mm": spec["plate_mm"], "cutout_mm": spec["cutout_mm"],
                 "relief_mm": spec["relief_mm"]}


def build_coupon(spec, opening, collection):
    obj = rounded("coupon", 26, 26, 0, 4, 3, collection)
    bevel(obj, 0.35)
    boolean(obj, box("coupon.relief", spec["relief_mm"], spec["relief_mm"],
                     -0.1, 4-spec["plate_mm"], collection))
    boolean(obj, box("coupon.opening", opening, opening, 4-spec["plate_mm"]-0.01, 4.1, collection))
    obj["role"] = "print_coupon"
    obj["opening_mm"] = opening
    return obj, {"centres_mm": [[0, 0]], "width_mm": 26, "depth_mm": 26,
                 "height_mm": 4, "floor_mm": 0, "plate_mm": spec["plate_mm"],
                 "cutout_mm": opening, "relief_mm": spec["relief_mm"], "ring": None}


def hardware(spec, plan, origin, name, collection, mats):
    ox, oy = origin
    z = spec["height_mm"]
    for index, (x, y) in enumerate(plan["centres_mm"]):
        switch = box(name + ".switch.PROXY", 13.8, 13.8, z-4.5, z+4.7, collection, x, y)
        bevel(switch, 0.5)
        assign_material(switch, mats["switch"])
        stem = box(name + ".blue.stem.PROXY", 4, 1.2, z+4.7, z+7, collection, x, y)
        boolean(stem, box("cross", 1.2, 4, z+4.7, z+7, collection, x, y), "UNION")
        assign_material(stem, mats["blue"])
        cap = rounded(name + ".keycap.PROXY", 18, 18, z+5, z+11, 2, collection, x, y)
        bevel(cap, 0.65)
        boolean(cap, rounded("cap.underside", 16, 16, z+4.9, z+9, 1, collection, x, y))
        assign_material(cap, mats["caps"][index % len(mats["caps"])])
        for obj in (switch, stem, cap):
            obj.location = (ox, oy, 0)
            obj["role"] = "display_only_NOT_FOR_PRINT"
        if plan["outline"] == "cat":
            for ex in (-3.1, 3.1):
                eye = cylinder("cat.eye.PROXY", 0.8, z+11, z+11.12, collection, x+ex, y+1.3)
                assign_material(eye, mats["switch"])
                eye.location = (ox, oy, 0)
            nose = polygon_prism("cat.nose.PROXY", [(x-1,y-1), (x+1,y-1), (x,y-2.1)],
                                 z+11, z+11.12, collection)
            assign_material(nose, mats["switch"])
            nose.location = (ox, oy, 0)


def label(text, x, y, size, collection, mat):
    data = bpy.data.curves.new("label", "FONT")
    data.body = text
    data.align_x = "CENTER"
    data.size = size
    obj = bpy.data.objects.new(text, data)
    collection.objects.link(obj)
    obj.location = (x, y, 0.04)
    obj.data.materials.append(mat)
    return obj


def studio(scene, collection, items, output_dir):
    # Frame actual geometry including optional coupons and maximum layouts.
    points = [obj.matrix_world @ Vector(corner) for obj in items for corner in obj.bound_box]
    min_x, max_x = min(p.x for p in points), max(p.x for p in points)
    min_y, max_y = min(p.y for p in points)-10, max(p.y for p in points)+10
    cx, cy = (min_x+max_x)/2, (min_y+max_y)/2
    span = max(max_x-min_x+30, (max_y-min_y+30)*1.65)
    ground = rounded("Studio ground", span*2, span*2, -2, -0.1, 15, collection, cx, cy)
    ground.data.materials.append(material("background", (0.045, 0.065, 0.105, 1), 0.72))
    cam_data = bpy.data.cameras.new(OWNER + ".camera")
    cam = bpy.data.objects.new(OWNER + ".camera", cam_data)
    collection.objects.link(cam)
    target = Vector((cx, cy, 4))
    cam.location = target + Vector((0.22, -0.8, 1.15))*span
    cam.rotation_euler = (target-cam.location).to_track_quat("-Z", "Y").to_euler()
    cam_data.type = "ORTHO"
    cam_data.ortho_scale = span
    cam_data.clip_end = 5000
    scene.camera = cam
    for name, offset, power, size in [("key", (-0.4,-0.4,0.9), 800, 0.6),
                                       ("fill", (0.5,-0.1,0.6), 500, 0.5),
                                       ("rim", (0,0.6,0.8), 1000, 0.5)]:
        data = bpy.data.lights.new(name, "AREA")
        # Native coordinates are mm; Blender lighting evaluates scene scale.
        data.energy = power*(span/9)**2
        data.shape = "DISK"
        data.size = span*size
        obj = bpy.data.objects.new(name, data)
        collection.objects.link(obj)
        obj.location = target + Vector(offset)*span
        obj.rotation_euler = (target-obj.location).to_track_quat("-Z", "Y").to_euler()
    scene.world = bpy.data.worlds.new(OWNER + ".world")
    scene.world.use_nodes = True
    scene.world.node_tree.nodes["Background"].inputs["Color"].default_value = (0.18,0.21,0.28,1)
    scene.world.node_tree.nodes["Background"].inputs["Strength"].default_value = 0.4
    scene.render.engine = "CYCLES"
    scene.cycles.samples = 32
    scene.cycles.use_denoising = True
    scene.render.resolution_x, scene.render.resolution_y = 1600, 1000
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = "PNG"
    scene.render.filepath = str(output_dir / "preview.png")
    scene.view_settings.view_transform = "AgX"


def build_scene(overrides, output_dir, save_blend=False, render=False):
    spec = validate_spec(overrides)
    output_dir = Path(output_dir).expanduser().resolve()
    if output_dir.exists() and any(output_dir.iterdir()):
        raise FileExistsError(f"Output directory must be empty: {output_dir}")
    if bpy.data.scenes.get(OWNER) or bpy.data.collections.get(OWNER):
        raise ValueError("Clicker-owned scene/collection exists; preserve it before regeneration")
    output_dir.mkdir(parents=True, exist_ok=True)
    previous_scene = bpy.context.window.scene if bpy.context.window else None
    scene = bpy.data.scenes.new(OWNER)
    scene.unit_settings.system = "METRIC"
    scene.unit_settings.length_unit = "MILLIMETERS"
    scene.unit_settings.scale_length = 0.001
    root = bpy.data.collections.new(OWNER)
    scene.collection.children.link(root)
    parts = bpy.data.collections.new(OWNER + ".PRINT")
    proxies = bpy.data.collections.new(OWNER + ".DISPLAY_ONLY")
    presentation = bpy.data.collections.new(OWNER + ".STUDIO")
    for child in (parts, proxies, presentation):
        root.children.link(child)
    if bpy.context.window:
        bpy.context.window.scene = scene
    records, items = [], []
    try:
        ink = material("labels", (0.78,0.85,0.96,1), 0.6)
        mats = {"switch": material("switch", (0.015,0.022,0.04,1)),
                "blue": material("blue stem", (0.05,0.25,0.95,1)),
                "caps": [material("ivory", (0.94,0.9,0.76,1)),
                         material("gold", (1,0.62,0.08,1)),
                         material("pink", (0.96,0.38,0.58,1)),
                         material("sky", (0.22,0.68,0.95,1))]}
        widths = [layout(spec, name)["width_mm"] for name in spec["presets"]]
        cursor = -(sum(widths)+18*(len(widths)-1))/2
        for name, width in zip(spec["presets"], widths):
            obj, plan = build_housing(spec, name, parts)
            assign_material(obj, material(name, PRESETS[name]["color"]))
            path = output_dir / (name + "_housing.stl")
            export_stl(obj, path)
            x, y = cursor + width/2, 25
            obj.location = (x, y, 0)
            cursor += width + 18
            records.append({"kind": "housing", "name": name, "file": path.name,
                            "sha256": digest(path), **plan})
            if spec["preview_hardware"]:
                hardware(spec, plan, (x,y), name, proxies, mats)
            label(name.upper(), x, y-plan["depth_mm"]/2-7, 3.2, presentation, ink)
            items.append(obj)
        if spec["coupons"]:
            depth = max(layout(spec, n)["depth_mm"] for n in spec["presets"])
            coupon_y = 25 - depth/2 - 36
            for i, delta in enumerate(spec["coupon_offsets_mm"]):
                opening = round(spec["cutout_mm"] + delta, 4)
                obj, plan = build_coupon(spec, opening, parts)
                obj.name = f"coupon.{opening:.4f}mm"
                assign_material(obj, mats["caps"][0])
                path = output_dir / (f"coupon_{opening:.4f}".replace(".", "p") + "mm.stl")
                export_stl(obj, path)
                obj.location = ((i-(len(spec["coupon_offsets_mm"])-1)/2)*31, coupon_y, 0)
                records.append({"kind": "coupon", "name": obj.name, "file": path.name,
                                "sha256": digest(path), **plan})
                label(f"{opening:g} mm", obj.location.x, coupon_y-18, 2.6, presentation, ink)
                items.append(obj)
        bpy.context.view_layer.update()
        studio(scene, presentation, items, output_dir)
        if render:
            bpy.ops.render.render(write_still=True, scene=scene.name)
        if save_blend:
            for screen in bpy.data.screens:
                for area in screen.areas:
                    if area.type == "VIEW_3D":
                        area.spaces.active.region_3d.view_perspective = "CAMERA"
                        area.spaces.active.shading.color_type = "MATERIAL"
            bpy.ops.wm.save_as_mainfile(filepath=str(output_dir / "keyboard_clickers.blend"), copy=True)
        manifest = {"schema": "keyboard-clicker.v1", "blender": bpy.app.version_string,
                    "coordinate_units": "mm", "scale_length": 0.001, "stl_scale": 1,
                    "parameters": spec, "exports": records,
                    "sources": {p.name: digest(p) for p in [Path(__file__), SCRIPT_DIR/"clicker_spec.py"]},
                    "physical_fit": "BLOCKED: exact switch identity and physical coupon result pending",
                    "slicing": "BLOCKED: not performed", "hardware_proxies": "DISPLAY_ONLY; excluded from STL",
                    "blend": "keyboard_clickers.blend" if save_blend else None,
                    "preview": "preview.png" if render else None}
        manifest["artifact_hashes"] = {
            name: digest(output_dir/name) for name in [manifest["blend"], manifest["preview"]] if name
        }
        (output_dir/"manifest.json").write_text(json.dumps(manifest, indent=2)+"\n")
        return manifest
    finally:
        if bpy.context.window and previous_scene:
            bpy.context.window.scene = previous_scene


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--spec", type=Path)
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument("--render", action="store_true")
    options = parser.parse_args(sys.argv[sys.argv.index("--")+1:] if "--" in sys.argv else [])
    spec = json.loads(options.spec.read_text()) if options.spec else {}
    manifest = build_scene(spec, options.output_dir, save_blend=True, render=options.render)
    print(json.dumps({"status": "GENERATED", "exports": len(manifest["exports"]),
                      "manifest": str(options.output_dir/"manifest.json")}))


if __name__ == "__main__":
    main()
