"""Trusted batch worker; operates only on task-owned STL copies in a fresh process."""

import json
import math
from pathlib import Path
import sys

import bpy
import bmesh
from mathutils import Vector


def volume(obj):
    bm = bmesh.new()
    try:
        bm.from_mesh(obj.data)
        return bm.calc_volume(signed=True)
    finally:
        bm.free()


def solid(obj):
    bm = bmesh.new()
    try:
        bm.from_mesh(obj.data)
        if not bm.faces or any(not edge.is_manifold for edge in bm.edges) or bm.calc_volume(signed=True) <= 0:
            raise ValueError(f"Invalid closed solid: {obj.name}")
    finally:
        bm.free()


def copy_object(obj, name):
    result = bpy.data.objects.new(name, obj.data.copy())
    bpy.context.scene.collection.objects.link(result)
    return result


def delete(obj):
    mesh = obj.data
    bpy.data.objects.remove(obj, do_unlink=True)
    if mesh.users == 0:
        bpy.data.meshes.remove(mesh)


def bake(obj):
    obj.data.transform(obj.matrix_world)
    obj.matrix_world.identity()
    obj.data.update()


def boolean(obj, cutter, operation):
    modifier = obj.modifiers.new("Print assembly " + operation, "BOOLEAN")
    modifier.operation = operation
    modifier.solver = "EXACT"
    modifier.object = cutter
    bpy.context.view_layer.objects.active = obj
    bpy.ops.object.modifier_apply(modifier=modifier.name)
    obj.data.update()


def cylinder(center, normal, radius, start, end):
    normal = Vector(normal)
    location = Vector(center) + normal * ((start + end) / 2)
    bpy.ops.mesh.primitive_cylinder_add(vertices=64, radius=radius, depth=end - start, location=location)
    result = bpy.context.object
    result.rotation_mode = "QUATERNION"
    result.rotation_quaternion = Vector((0, 0, 1)).rotation_difference(normal)
    bpy.context.view_layer.update()
    bake(result)
    return result


def contained(obj, probe):
    expected = volume(probe)
    test = copy_object(probe, "Containment test")
    try:
        boolean(test, obj, "INTERSECT")
        return abs(volume(test) - expected) <= max(1e-5, expected * 1e-4)
    finally:
        delete(test)


def split(obj, cut):
    origin = Vector(cut["origin_mm"])
    normal = Vector(cut["normal"])
    extent = max((v.co - origin).length for v in obj.data.vertices) * 4 + 10
    outputs = []
    for sign, suffix in ((-1, "negative"), (1, "positive")):
        part = copy_object(obj, cut["source"] + "_" + suffix)
        bpy.ops.mesh.primitive_cube_add(size=1, location=origin + normal * sign * extent / 2)
        cutter = bpy.context.object
        cutter.scale = (extent, extent, extent)
        cutter.rotation_mode = "QUATERNION"
        cutter.rotation_quaternion = Vector((0, 0, 1)).rotation_difference(normal)
        bpy.context.view_layer.update()
        bake(cutter)
        try:
            boolean(part, cutter, "INTERSECT")
            solid(part)
        finally:
            delete(cutter)
        outputs.append(part)
    if abs(sum(volume(p) for p in outputs) - volume(obj)) > max(0.001, volume(obj) * 1e-5):
        raise ValueError("Cut did not preserve source volume")
    return outputs


def add_joint(negative, positive, plane, config):
    origin = Vector(plane["origin_mm"])
    normal = Vector(plane["normal"])
    u = normal.cross(Vector((1, 0, 0)) if abs(normal.x) < .9 else Vector((0, 1, 0))).normalized()
    v = normal.cross(u).normalized()
    r = config["radius_mm"]
    clearance = config["radial_clearance_mm"]
    depth = config["engagement_mm"]
    root = config["root_mm"]
    axial = config["axial_clearance_mm"]
    wall = config["min_wall_mm"]
    loose = config["kind"] == "loose_dowels"
    points = [vertex.co for obj in (negative, positive) for vertex in obj.data.vertices]
    ranges = [(min((p-origin).dot(a) for p in points), max((p-origin).dot(a) for p in points)) for a in (u, v)]
    # Deterministic center-first grid; retain clearance between adjacent sockets.
    fractions = (.5, .25, .75, .125, .875, .375, .625)
    centers = []
    for a in fractions:
        for b in fractions:
            center = origin + u * (ranges[0][0] + a * (ranges[0][1] - ranges[0][0])) + v * (ranges[1][0] + b * (ranges[1][1] - ranges[1][0]))
            if any((center - other).length < 2 * (r + clearance + wall) for other in centers):
                continue
            probes = [cylinder(center, normal, r + (clearance if loose else 0) + wall, -root - wall - (axial if loose else 0), 0),
                      cylinder(center, normal, r + clearance + wall, 0, depth + axial + wall)]
            try:
                feasible = contained(negative, probes[0]) and contained(positive, probes[1])
            finally:
                for probe in probes:
                    delete(probe)
            if feasible:
                centers.append(center)
            if len(centers) == config["count"]:
                break
        if len(centers) == config["count"]:
            break
    if len(centers) != config["count"]:
        raise ValueError("No connector layout satisfies the requested engagement, wall reserve and spacing; choose another cut or smaller calibrated connectors")
    features = []
    dowels = []
    # Validate all placements before making either final mating feature.
    for center in centers:
        before_negative, before_positive = volume(negative), volume(positive)
        pin = cylinder(center, normal, r, -root, depth)
        socket = cylinder(center, normal, r + clearance, -0.01, depth + axial)
        lower_socket = cylinder(center, normal, r + clearance, -root - axial, .01) if loose else None
        try:
            if loose:
                boolean(negative, lower_socket, "DIFFERENCE")
            else:
                boolean(negative, pin, "UNION")
            boolean(positive, socket, "DIFFERENCE")
        finally:
            if not loose:
                delete(pin)
            delete(socket)
            if lower_socket is not None:
                delete(lower_socket)
        solid(negative)
        solid(positive)
        # Polygonal cylinder cross section, not the idealized circular area.
        polygon_area = lambda radius: 32 * radius * radius * math.sin(2 * math.pi / 64)
        expected_pin = -polygon_area(r + clearance) * (root + axial) if loose else polygon_area(r) * depth
        expected_socket = polygon_area(r + clearance) * (depth + axial)
        actual_pin = volume(negative) - before_negative
        actual_socket = before_positive - volume(positive)
        if abs(actual_pin - expected_pin) > max(.001, expected_pin * .001) or abs(actual_socket - expected_socket) > max(.001, expected_socket * .001):
            raise ValueError("Connector Boolean volume check failed; mating surface may not match the plane")
        feature = dict(center_mm=list(center), normal=list(normal), negative_volume_delta_mm3=actual_pin,
                       socket_removed_mm3=actual_socket, feature_gate="PASS")
        if loose:
            pin.name = f"dowel_{negative.name}_{len(features) + 1}"
            feature["dowel_part"] = pin.name
            dowels.append(pin)
        features.append(feature)
    return dict(negative=negative.name, positive=positive.name, features=features, parameters=config,
                fit_gate="BLOCKED", fit_note="Removable alignment pins; physical retention and sliding fit require a representative PLA coupon"), dowels


def export_stl(obj, path):
    bpy.ops.object.select_all(action="DESELECT")
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    bpy.ops.wm.stl_export(filepath=str(path), export_selected_objects=True, global_scale=1,
                          use_scene_unit=False, apply_modifiers=True)


def preview(objects, colors, out):
    scene = bpy.context.scene
    for obj, color in zip(objects, colors):
        rgb = [int(color[i:i+2], 16) / 255 for i in (1, 3, 5)]
        obj.color = (*rgb, 1)
    # Explode along part centers, with a stable fallback for coincident centroids.
    center = sum((sum((v.co for v in o.data.vertices), Vector()) / len(o.data.vertices) for o in objects), Vector()) / len(objects)
    size = max((v.co - center).length for o in objects for v in o.data.vertices) * 2
    saved = [o.location.copy() for o in objects]
    for i, obj in enumerate(objects):
        centroid = sum((v.co for v in obj.data.vertices), Vector()) / len(obj.data.vertices)
        delta = centroid - center
        direction = delta.normalized() if delta.length > .001 else Vector((1 if i % 2 else -1, 0, 0))
        obj.location += direction * size * .18
    camera_data = bpy.data.cameras.new("Assembly preview")
    camera = bpy.data.objects.new("Assembly preview", camera_data)
    scene.collection.objects.link(camera)
    camera.location = center + Vector((1.4, -1.8, 1.2)) * size
    camera.rotation_euler = (center - camera.location).to_track_quat("-Z", "Y").to_euler()
    camera_data.type = "ORTHO"
    camera_data.ortho_scale = size * 1.7
    camera_data.clip_end = max(1000, size * 20)
    scene.camera = camera
    scene.render.engine = "BLENDER_WORKBENCH"
    scene.display.shading.light = "STUDIO"
    scene.display.shading.color_type = "OBJECT"
    scene.display.shading.show_shadows = True
    scene.display.shading.show_cavity = True
    scene.render.resolution_x = 1100
    scene.render.resolution_y = 850
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = "PNG"
    scene.render.filepath = str(out / "preview.png")
    try:
        bpy.ops.render.render(write_still=True)
        camera.location = center + Vector((1.4, -1.8, -1.2)) * size
        camera.rotation_euler = (center - camera.location).to_track_quat("-Z", "Y").to_euler()
        scene.render.filepath = str(out / "sockets.png")
        bpy.ops.render.render(write_still=True)
    finally:
        for obj, location in zip(objects, saved):
            obj.location = location


def run(job_path):
    job = json.loads(Path(job_path).read_text())
    out = Path(job["output_dir"])
    spec = job["spec"]
    # This worker is launched in a separate fresh process, never in the live scene.
    bpy.ops.object.select_all(action="SELECT")
    bpy.ops.object.delete(use_global=False)
    bpy.context.scene.unit_settings.system = "METRIC"
    bpy.context.scene.unit_settings.scale_length = .001
    parts = {}
    colors = {}
    for source in job["normalized_sources"]:
        before = set(bpy.data.objects)
        bpy.ops.wm.stl_import(filepath=source["path"], global_scale=1, use_scene_unit=False)
        imported = set(bpy.data.objects) - before
        if len(imported) != 1:
            raise ValueError("Expected one STL object")
        obj = imported.pop()
        obj.name = source["id"]
        bake(obj)
        solid(obj)
        parts[source["id"]] = obj
        colors[source["id"]] = source["color"]
    joints = []
    for cut in spec["cuts"]:
        source = parts.pop(cut["source"])
        negative, positive = split(source, cut)
        delete(source)
        for suffix, part in (("negative", negative), ("positive", positive)):
            part.name = cut["source"] + "_" + suffix
            parts[part.name] = part
            colors[part.name] = cut.get(suffix + "_color", colors[cut["source"]])
        record, dowels = add_joint(negative, positive, cut, spec["connector"])
        joints.append(record)
        for dowel in dowels:
            parts[dowel.name] = dowel
            colors[dowel.name] = colors[negative.name]
    for joint in spec["joints"]:
        record, dowels = add_joint(parts[joint["negative"]], parts[joint["positive"]], joint, spec["connector"])
        joints.append(record)
        for dowel in dowels:
            parts[dowel.name] = dowel
            colors[dowel.name] = colors[joint["negative"]]
    # Catch pre-existing overlaps and connector collisions with other assembly parts.
    collisions = []
    values = list(parts.values())
    for i, a in enumerate(values):
        for b in values[i + 1:]:
            a_min = Vector(tuple(min(v.co[k] for v in a.data.vertices) for k in range(3)))
            a_max = Vector(tuple(max(v.co[k] for v in a.data.vertices) for k in range(3)))
            b_min = Vector(tuple(min(v.co[k] for v in b.data.vertices) for k in range(3)))
            b_max = Vector(tuple(max(v.co[k] for v in b.data.vertices) for k in range(3)))
            if any(a_max[k] <= b_min[k] or b_max[k] <= a_min[k] for k in range(3)):
                continue
            intersection = copy_object(a, "Assembly collision test")
            try:
                boolean(intersection, b, "INTERSECT")
                overlap = abs(volume(intersection))
                if overlap > max(.001, min(volume(a), volume(b)) * 1e-6):
                    collisions.append(dict(parts=[a.name, b.name], overlap_mm3=overlap))
            finally:
                delete(intersection)
    if collisions:
        raise ValueError("Assembled solids overlap: " + json.dumps(collisions))
    records = []
    for name, obj in parts.items():
        path = out / (name + ".stl")
        export_stl(obj, path)
        records.append(dict(id=name, path=str(path), color=colors[name], volume_mm3=volume(obj)))
    preview(list(parts.values()), [colors[name] for name in parts], out)
    bpy.ops.wm.save_as_mainfile(filepath=str(out / "assembly.blend"))
    (out / "worker_report.json").write_text(json.dumps(dict(parts=records, joints=joints, collision_gate="PASS", blender_version=bpy.app.version_string), indent=2))


if __name__ == "__main__":
    run(sys.argv[sys.argv.index("--") + 1])
