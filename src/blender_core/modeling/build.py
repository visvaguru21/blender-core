"""Bounded, transactional Blender construction and actual render evidence."""

import base64
import math
import os
import tempfile
import time
import bpy
from mathutils import Vector
from .geometry import digest
from .planner import stop_reason


def _render(obj, extent):
    """Render one model in a fitted orthographic camera, restoring scene settings."""
    scene = bpy.context.scene
    render = scene.render
    saved = {
        k: getattr(render, k)
        for k in (
            "engine",
            "resolution_x",
            "resolution_y",
            "resolution_percentage",
            "film_transparent",
            "filepath",
        )
    }
    image_settings = {
        k: getattr(render.image_settings, k)
        for k in ("file_format", "color_mode", "color_depth")
    }
    old_camera = scene.camera
    old_nodes = scene.use_nodes
    hidden = [(o, o.hide_render) for o in scene.objects]
    camera_data = bpy.data.cameras.new("Modeling evidence camera")
    camera = bpy.data.objects.new("Modeling evidence camera", camera_data)
    scene.collection.objects.link(camera)
    light_data = bpy.data.lights.new("Modeling evidence light", "AREA")
    light = bpy.data.objects.new("Modeling evidence light", light_data)
    scene.collection.objects.link(light)
    path = None
    try:
        for other, _ in hidden:
            other.hide_render = other != obj
        factor = scene.unit_settings.scale_length * 1000
        size = max(extent) / factor * 1.1
        camera.location = (0, -size * 3, extent[2] / factor / 2)
        camera.rotation_euler = (math.pi / 2, 0, 0)
        camera_data.type = "ORTHO"
        camera_data.ortho_scale = size
        camera_data.clip_end = max(size * 10, 1000)
        camera_data.clip_start = max(size / 10000, 0.000001)
        light.location = (size, -size, size * 2)
        light.rotation_euler = (
            (Vector((0, 0, extent[2] / factor / 2)) - light.location)
            .to_track_quat("-Z", "Y")
            .to_euler()
        )
        light_data.energy = 1000
        light_data.shape = "DISK"
        light_data.size = size * 2
        scene.camera = camera
        scene.use_nodes = False
        render.engine = "BLENDER_EEVEE"
        render.resolution_x = 256
        render.resolution_y = 256
        render.resolution_percentage = 100
        render.film_transparent = True
        render.image_settings.file_format = "PNG"
        render.image_settings.color_mode = "RGBA"
        render.image_settings.color_depth = "8"
        fd, path = tempfile.mkstemp(suffix=".png", prefix="blender-core-render-")
        os.close(fd)
        render.filepath = path
        bpy.ops.render.render(write_still=True)
        image = bpy.data.images.load(path, check_existing=False)
        try:
            import numpy as np

            pixels = np.array(image.pixels[:], dtype=float).reshape(256, 256, 4)
            mask = pixels[::-1, :, 3] > 0.5
            if not mask.any():
                raise RuntimeError("Rendered mask is empty")
            raw = open(path, "rb").read()
            if not raw:
                raise RuntimeError("Render artifact is empty")
            return dict(
                png="data:image/png;base64," + base64.b64encode(raw).decode(),
                sha256=__import__("hashlib").sha256(raw).hexdigest(),
                width=256,
                height=256,
                mask=mask.tolist(),
                camera=dict(type="orthographic", view="front", scale_mm=size * factor),
            )
        finally:
            bpy.data.images.remove(image)
    finally:
        for o, value in hidden:
            o.hide_render = value
        scene.camera = old_camera
        scene.use_nodes = old_nodes
        for key, value in saved.items():
            setattr(render, key, value)
        for key, value in image_settings.items():
            setattr(render.image_settings, key, value)
        bpy.data.objects.remove(camera, do_unlink=True)
        bpy.data.cameras.remove(camera_data)
        bpy.data.objects.remove(light, do_unlink=True)
        bpy.data.lights.remove(light_data)
        if path and os.path.isfile(path):
            os.unlink(path)


def _construct(plan, iteration):
    factor = bpy.context.scene.unit_settings.scale_length * 1000
    x, y, z = [d / factor for d in plan["dimensions_mm"]]
    technique = plan["technique"]
    if technique == "box":
        bpy.ops.mesh.primitive_cube_add(size=1, location=(0, 0, z / 2))
    elif technique == "sphere":
        bpy.ops.mesh.primitive_uv_sphere_add(
            segments=48, ring_count=32, radius=0.5, location=(0, 0, z / 2)
        )
    elif technique == "cylinder":
        bpy.ops.mesh.primitive_cylinder_add(
            vertices=64, radius=0.5, depth=1, location=(0, 0, z / 2)
        )
    else:
        profile = plan["reference"]["profile"]
        count = min(len(profile), [32, 64, 128][iteration])
        segments = 64
        vertices = []
        faces = []
        for j in range(count):
            u = j / (count - 1)
            index = min(len(profile) - 1, round(u * (len(profile) - 1)))
            radius = profile[index] * x / 2
            for i in range(segments):
                theta = 2 * math.pi * i / segments
                vertices.append(
                    (radius * math.cos(theta), radius * math.sin(theta), u * z)
                )
        for j in range(count - 1):
            for i in range(segments):
                a = j * segments + i
                b = j * segments + (i + 1) % segments
                faces.append((a, b, b + segments, a + segments))
        faces += [
            tuple(reversed(range(segments))),
            tuple((count - 1) * segments + i for i in range(segments)),
        ]
        mesh = bpy.data.meshes.new("Reference revolve")
        mesh.from_pydata(vertices, [], faces)
        mesh.update()
        obj = bpy.data.objects.new("Reference revolve", mesh)
        bpy.context.scene.collection.objects.link(obj)
        return obj
    obj = bpy.context.object
    obj.dimensions = (x, y, z)
    # Bake dimension scaling into vertices without context-sensitive transform operators.
    for v in obj.data.vertices:
        v.co = [v.co[i] * obj.scale[i] for i in range(3)]
    obj.scale = (1, 1, 1)
    obj.data.update()
    return obj


def execute(request):
    from .scene import (
        _assert_response_fits,
        _check_revision,
        _save,
        _state,
        snapshot,
    )

    plan = request["plan"]
    # Verify plan integrity including evidence and limits; never execute arbitrary client steps.
    from .planner import make_plan

    checked = make_plan(plan["request"])
    if checked.get("status") != "planned":
        raise ValueError("Plan needs clarification before execution")
    if checked["plan_id"] != plan.get("plan_id") or digest(checked) != digest(plan):
        raise ValueError("Plan changed; review again")
    if request.get("confirm_assumptions") is not True:
        raise ValueError("Review and confirm assumptions before building")
    before = snapshot()
    _assert_response_fits(before)
    _check_revision(request, before)
    state = _state()
    if state.get("pending"):
        raise ValueError("Finish the pending edit first")
    if len(state.get("history", [])) >= 30:
        raise ValueError("Scene checkpoint limit reached")
    if bpy.context.mode != "OBJECT":
        raise ValueError("Switch Blender to Object Mode")
    selected = list(bpy.context.selected_objects)
    active = bpy.context.view_layer.objects.active
    start = time.monotonic()
    scores = []
    attempts = []
    best = None
    objects = []
    try:
        import numpy as np

        for iteration in range(plan["limits"]["max_iterations"]):
            if time.monotonic() - start >= plan["limits"]["max_seconds"]:
                break
            obj = _construct(plan, iteration)
            objects.append(obj)
            render = _render(obj, plan["dimensions_mm"])
            metrics = {}
            score = 0
            if plan["reference"]:
                # Reference is placed into the identical world-mm camera framing.
                from .planner import compare_masks

                mask = np.array(plan["reference"]["mask"], dtype=np.uint8) * 255
                scale = 256 / render["camera"]["scale_mm"]
                width = max(1, round(plan["dimensions_mm"][0] * scale))
                height = max(1, round(plan["dimensions_mm"][2] * scale))
                rows = np.minimum(
                    mask.shape[0] - 1,
                    ((np.arange(height) + 0.5) * mask.shape[0] / height).astype(int),
                )
                cols = np.minimum(
                    mask.shape[1] - 1,
                    ((np.arange(width) + 0.5) * mask.shape[1] / width).astype(int),
                )
                image = mask[np.ix_(rows, cols)]
                reference = np.zeros((256, 256), dtype=bool)
                left = (256 - width) // 2
                top = (256 - height) // 2
                reference[top : top + height, left : left + width] = (
                    np.array(image) > 127
                )
                metrics = compare_masks(reference, render["mask"])
                score = metrics["silhouette_iou"]
                scores.append(score)
            attempts.append(
                dict(
                    iteration=iteration + 1,
                    strategy=(
                        "primitive"
                        if not plan["reference"]
                        else f"revolve profile samples {[32,64,128][iteration]}"
                    ),
                    metrics=metrics,
                    render_sha256=render["sha256"],
                )
            )
            if best is None or score > best[0]:
                best = (score, obj, render)
            reason = stop_reason(scores, start, time.monotonic(), plan["limits"])
            if not plan["reference"]:
                reason = "single primitive build"
            if reason:
                break
        if best is None:
            raise RuntimeError(
                "Time limit expired before usable geometry and render evidence"
            )
        for obj in objects:
            if obj != best[1]:
                mesh = obj.data
                bpy.data.objects.remove(obj, do_unlink=True)
                bpy.data.meshes.remove(mesh)
        obj = best[1]
        obj.name = "Modeling " + plan["technique"]
        after = snapshot()
        for old in before["objects"]:
            if old != next((o for o in after["objects"] if o["id"] == old["id"]), None):
                raise RuntimeError("Build changed a protected pre-existing object")
        target = next(o for o in after["objects"] if o["id"] == obj["blender_core_id"])
        dimensions = [
            max(v[a] for v in target["vertices"])
            - min(v[a] for v in target["vertices"])
            for a in range(3)
        ]
        errors = [abs(a - b) for a, b in zip(dimensions, plan["dimensions_mm"])]
        # Edge incidence is measured on actual source polygons, independent from silhouette.
        incidence = {}
        for poly in obj.data.polygons:
            verts = list(poly.vertices)
            for a, b in zip(verts, verts[1:] + verts[:1]):
                key = tuple(sorted((a, b)))
                incidence[key] = incidence.get(key, 0) + 1
        validation = dict(
            preservation="PASS",
            dimensions="PASS" if max(errors) <= plan["tolerance_mm"] else "FAIL",
            dimensions_mm=dimensions,
            dimension_errors_mm=errors,
            closed_edges=(
                "PASS"
                if incidence and all(n == 2 for n in incidence.values())
                else "FAIL"
            ),
            silhouette=(
                ("PASS" if best[0] >= 0.97 else "FAIL")
                if plan["reference"]
                else "NOT_APPLICABLE"
            ),
            silhouette_iou=best[0] if plan["reference"] else None,
            appearance="BLOCKED",
            hidden_geometry="BLOCKED",
            semantic_features="BLOCKED",
            self_intersection="BLOCKED",
        )
        evidence = {k: v for k, v in best[2].items() if k != "mask"}
        checkpoint = dict(
            id=__import__("uuid").uuid4().hex,
            kind="build",
            status=(
                "failed"
                if any(value == "FAIL" for value in validation.values())
                else "verified"
            ),
            object_id=target["id"],
            before_revision=before["revision"],
            after_revision=after["revision"],
            validation=validation,
            plan=plan,
            attempts=attempts,
            stop_reason=reason or "time_limit",
            render=evidence,
            elapsed_seconds=time.monotonic() - start,
        )
        state["pending"] = checkpoint
        _save(state)
        response = dict(scene=snapshot(), checkpoint=checkpoint, status="review")
        _assert_response_fits(response)
        return response
    except Exception:
        state.pop("pending", None)
        _save(state)
        for obj in objects:
            try:
                mesh = obj.data
                bpy.data.objects.remove(obj, do_unlink=True)
                if mesh.users == 0:
                    bpy.data.meshes.remove(mesh)
            except ReferenceError:
                pass
        raise
    finally:
        for obj in bpy.context.selected_objects:
            obj.select_set(False)
        for obj in selected:
            if obj.name in bpy.context.scene.objects:
                obj.select_set(True)
        bpy.context.view_layer.objects.active = active
