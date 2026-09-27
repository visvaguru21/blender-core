"""Trusted Blender-side modeling commands. Invoked on the bridge's main-thread queue.

Checkpoints and annotations live in the .blend; save the project to persist across
Blender restarts. No generated Python or external services are used by this API.
"""

import json
import math
import numbers
import uuid
import bpy
from mathutils import Vector
from blender_core.mcp.bridge_protocol import encode_message, make_response
from .geometry import digest, vector, positive, surface_region, segment_distance

KEY = "blender_core_modeling_v1"
MAX_VERTICES = 18000
MAX_TRIANGLES = 30000
MAX_CHANNEL_ITEMS = 200000
RUNTIME_NORMAL_ATTRIBUTES = {".normal", ".vertex_normal", ".corner_normal"}


def _assert_response_fits(value):
    """Reject an oversized bridge result before a mutation can escape."""
    # Leave room for the real request id and framing overhead.
    encode_message(make_response("x" * 128, "success", result=value))


def _mesh_channel_fingerprint(obj):
    """Hash editable mesh channels that geometry snapshots do not otherwise expose."""
    if obj.type != "MESH":
        return None
    mesh = obj.data
    payload = {
        "polygons": [
            (int(poly.material_index), bool(poly.use_smooth)) for poly in mesh.polygons
        ],
        "uv_layers": [],
        "attributes": [],
        "vertex_groups": [],
    }
    item_count = len(payload["polygons"])
    for layer in mesh.uv_layers:
        if item_count + len(layer.data) > MAX_CHANNEL_ITEMS:
            raise ValueError("Mesh channel fingerprint limit exceeded")
        values = [(float(item.uv.x), float(item.uv.y)) for item in layer.data]
        item_count += len(values)
        payload["uv_layers"].append((layer.name, values))
    for attribute in mesh.attributes:
        if attribute.name in RUNTIME_NORMAL_ATTRIBUTES:
            continue
        if item_count + len(attribute.data) > MAX_CHANNEL_ITEMS:
            raise ValueError("Mesh channel fingerprint limit exceeded")
        values = []
        for item in attribute.data:
            for field in ("vector", "color", "value", "string"):
                try:
                    value = getattr(item, field)
                except (AttributeError, TypeError, RuntimeError):
                    continue
                values.append(_stable_channel_value(value))
                break
            else:
                raise ValueError(
                    f"Unsupported mesh attribute data type: {attribute.name}"
                )
        item_count += len(values)
        payload["attributes"].append(
            (attribute.name, attribute.domain, attribute.data_type, values)
        )
    for group in obj.vertex_groups:
        if item_count + len(mesh.vertices) > MAX_CHANNEL_ITEMS:
            raise ValueError("Mesh channel fingerprint limit exceeded")
        values = []
        for vertex_index in range(len(mesh.vertices)):
            try:
                values.append(float(group.weight(vertex_index)))
            except RuntimeError:
                values.append(None)
        item_count += len(values)
        payload["vertex_groups"].append((group.name, int(group.index), values))
    return digest(payload)


def _stable_channel_value(value):
    if isinstance(value, (str, bool, int)):
        return value
    if isinstance(value, numbers.Real):
        value = float(value)
        if not math.isfinite(value):
            raise ValueError("Mesh channel contains a non-finite number")
        return value
    if isinstance(value, (bytes, bytearray)):
        return tuple(value)
    try:
        return tuple(_stable_channel_value(item) for item in value)
    except TypeError as exc:
        raise ValueError("Unsupported mesh channel value") from exc


def _state():
    return json.loads(bpy.context.scene.get(KEY, "{}"))


def _save(state):
    bpy.context.scene[KEY] = json.dumps(state, allow_nan=False)


def _objects():
    seen = set()
    for obj in bpy.context.scene.objects:
        uid = obj.get("blender_core_id")
        scene = bpy.context.scene
        # Object.copy() also copies custom UUIDs. A scene-owned ID pointer retains
        # the original owner across duplication, renaming and .blend reloads.
        owner = scene.get("blender_core_owner_" + uid) if uid else None
        if not uid or uid in seen or (owner is not None and owner != obj):
            uid = uuid.uuid4().hex
            obj["blender_core_id"] = uid
        scene["blender_core_owner_" + uid] = obj
        seen.add(uid)
        yield uid, obj


def _object(uid):
    for key, obj in _objects():
        if key == uid:
            return obj
    raise ValueError("Object no longer exists; select again")


def _factor():
    return positive(bpy.context.scene.unit_settings.scale_length, "scene scale") * 1000


def _mesh(obj, factor):
    depsgraph = bpy.context.evaluated_depsgraph_get()
    evaluated = obj.evaluated_get(depsgraph)
    mesh = evaluated.to_mesh()
    try:
        if mesh is None:
            return [], []
        if len(mesh.vertices) > MAX_VERTICES:
            raise ValueError(
                f"{obj.name}: preview limited to {MAX_VERTICES} vertices; simplify explicitly in Blender"
            )
        mesh.calc_loop_triangles()
        if len(mesh.loop_triangles) > MAX_TRIANGLES:
            raise ValueError(f"{obj.name}: preview triangle limit exceeded")
        return (
            [list((obj.matrix_world @ v.co) * factor) for v in mesh.vertices],
            [list(t.vertices) for t in mesh.loop_triangles],
        )
    finally:
        evaluated.to_mesh_clear()


def snapshot():
    bpy.context.view_layer.update()
    factor = _factor()
    if any(
        instance.is_instance
        for instance in bpy.context.evaluated_depsgraph_get().object_instances
    ):
        raise ValueError(
            "Instanced geometry preview is unavailable; realize instances explicitly in Blender"
        )
    objects = []
    for uid, obj in _objects():
        vertices, triangles = (
            _mesh(obj, factor)
            if obj.type in {"MESH", "CURVE", "SURFACE", "FONT"}
            else ([], [])
        )
        editable = (
            obj.type == "MESH"
            and not obj.modifiers
            and not obj.data.shape_keys
            and (obj.data.users - int(obj.data.use_fake_user)) == 1
            and not obj.library
            and not obj.data.library
        )
        materials = []
        for slot in obj.material_slots:
            mat = slot.material
            materials.append(
                None
                if mat is None
                else [
                    mat.name,
                    list(mat.diffuse_color),
                    (
                        [
                            (
                                n.name,
                                n.type,
                                [
                                    (i.name, str(i.default_value))
                                    for i in n.inputs
                                    if hasattr(i, "default_value")
                                ],
                            )
                            for n in mat.node_tree.nodes
                        ]
                        if mat.use_nodes
                        else []
                    ),
                ]
            )
        objects.append(
            dict(
                id=uid,
                name=obj.name,
                type=obj.type,
                matrix_world=[list(row) for row in obj.matrix_world],
                vertices=vertices,
                triangles=triangles,
                marker=obj.get("blender_core_marker"),
                editable=bool(editable),
                materials=materials,
                mesh_channel_fingerprint=_mesh_channel_fingerprint(obj),
                paths=(
                    [
                        [
                            list((obj.matrix_world @ Vector(p.co[:3])) * factor)
                            for p in spline.points
                        ]
                        for spline in obj.data.splines
                        if spline.type == "POLY"
                    ]
                    if obj.type == "CURVE"
                    else []
                ),
                hidden=obj.hide_get(),
                hide_render=obj.hide_render,
            )
        )
    if (
        sum(len(o["triangles"]) for o in objects) > MAX_TRIANGLES
        or sum(len(o["vertices"]) for o in objects) > MAX_VERTICES
    ):
        raise ValueError(
            "Scene exceeds preview triangle limit; isolate a smaller task scene"
        )
    revision = digest(
        dict(objects=objects, scale_length=bpy.context.scene.unit_settings.scale_length)
    )
    state = _state()
    return dict(
        revision=revision,
        coordinate_space="BLENDER_WORLD_MM_Z_UP",
        unit="mm",
        scale_length=bpy.context.scene.unit_settings.scale_length,
        objects=objects,
        annotations=state.get("annotations", []),
        history=[
            dict(
                id=h["id"],
                status=h["status"],
                validation=h.get("validation"),
                plan=dict(
                    description=h["plan"].get("description"),
                    request=dict(
                        instruction=h["plan"].get("request", {}).get("instruction")
                    ),
                ),
            )
            for h in state.get("history", [])
        ],
        pending=state.get("pending"),
        capabilities=dict(
            surface_offset=True,
            spatial_comments=True,
            marker_regions=True,
            primitive_build=True,
            reference_revolve=True,
            general_photo_reconstruction=False,
            sculpt=False,
            topology_edit=False,
        ),
        persistence="Saved with the Blender project; save .blend to retain annotations and checkpoints across restarts",
    )


def _check_revision(request, snap):
    if request.get("revision") != snap["revision"]:
        raise ValueError("Stale scene revision; refresh and select again")


def _editable(obj):
    if bpy.context.mode != "OBJECT":
        raise ValueError("Switch Blender to Object Mode before editing")
    if (
        obj.type != "MESH"
        or obj.modifiers
        or obj.data.shape_keys
        or (obj.data.users - int(obj.data.use_fake_user)) != 1
        or obj.library
        or obj.data.library
    ):
        raise ValueError(
            "Editing requires a local single-user mesh without modifiers or shape keys; prepare it explicitly in Blender"
        )
    if abs(obj.matrix_world.determinant()) < 1e-12:
        raise ValueError("Singular object transform cannot be edited")
    if obj.get("blender_core_marker"):
        raise ValueError("A guide cannot be the edited model")


def _marker_weights(obj, record, selection):
    ids = selection.get("marker_ids", [])
    if not ids or len(ids) > 16:
        raise ValueError("Choose between one and sixteen registered guides")
    weights = {}
    factor = _factor()
    for uid in ids:
        marker = _object(uid)
        kind = marker.get("blender_core_marker")
        if kind not in {"box", "sphere", "path"}:
            raise ValueError(
                "Guide must be explicitly registered as box, sphere or path"
            )
        inverse = marker.matrix_world.inverted()
        if kind == "path":
            radius = positive(selection.get("radius_mm"), "radius_mm")
            paths = []
            for spline in marker.data.splines:
                if spline.type != "POLY":
                    raise ValueError(
                        "Path selection currently requires a polyline curve"
                    )
                points = [
                    list((marker.matrix_world @ Vector(p.co[:3])) * factor)
                    for p in spline.points
                ]
                paths.extend(zip(points, points[1:]))
                if spline.use_cyclic_u and len(points) > 1:
                    paths.append((points[-1], points[0]))
            if not paths:
                raise ValueError("Path contains no line segments")
        else:
            bounds = list(marker.bound_box)
            low = [min(v[a] for v in bounds) for a in range(3)]
            high = [max(v[a] for v in bounds) for a in range(3)]
            half = [(b - a) / 2 for a, b in zip(low, high)]
            if min(half) <= 0:
                raise ValueError("Guide has zero volume")
            center = [(a + b) / 2 for a, b in zip(low, high)]
        for i, p in enumerate(record["vertices"]):
            if kind == "path":
                d = min(segment_distance(p, a, b) for a, b in paths) / radius
            else:
                local = inverse @ (Vector(p) / factor)
                normalized = [abs((local[a] - center[a]) / half[a]) for a in range(3)]
                d = (
                    max(normalized)
                    if kind == "box"
                    else math.sqrt(sum(x * x for x in normalized))
                )
            if d < 1:
                weights[i] = max(weights.get(i, 0), (1 - d) ** 2)
    return weights


def plan(request):
    snap = snapshot()
    _check_revision(request, snap)
    if _state().get("pending"):
        raise ValueError("Accept or undo the pending edit first")
    if len(_state().get("history", [])) >= 30:
        raise ValueError(
            "This scene has reached the 30-edit checkpoint limit; continue in a new task scene"
        )
    selection = request["selection"]
    if selection.get("coordinate_space") != "BLENDER_WORLD_MM_Z_UP":
        raise ValueError("Selection must use Blender world millimetres, Z-up")
    obj = _object(selection["object_id"])
    _editable(obj)
    record = next(o for o in snap["objects"] if o["id"] == selection["object_id"])
    protected_objects = request.get("protected_objects", [])
    known_ids = {o["id"] for o in snap["objects"]}
    if not set(protected_objects) <= known_ids:
        raise ValueError("Protected object is missing; select again")
    if record["id"] in protected_objects:
        raise ValueError("Target object is protected")
    protected = selection.get("protected_vertices", [])
    if any(
        not isinstance(i, int) or i < 0 or i >= len(record["vertices"])
        for i in protected
    ):
        raise ValueError("Protected vertex is missing; select again")
    kind = selection.get("type")
    if kind == "surface":
        point, weights = surface_region(
            record["vertices"],
            record["triangles"],
            selection["triangle_index"],
            selection["barycentric"],
            selection["radius_mm"],
            protected,
        )
    elif kind == "markers":
        point = None
        weights = _marker_weights(obj, record, selection)
    else:
        raise ValueError(
            "Supported selections: visible surface pin or through-volume markers"
        )
    weights = {i: w for i, w in weights.items() if i not in protected}
    if not weights:
        raise ValueError(
            "No vertices inside region; enlarge it or explicitly subdivide the mesh in Blender"
        )
    instruction = request.get("instruction", "").strip()
    if not instruction or len(instruction) > 2000:
        raise ValueError("Attach an instruction (1–2000 characters)")
    operation = request.get("operation", {})
    if operation.get("type") != "surface_offset":
        raise ValueError(
            "Only measured surface_offset is implemented; other instructions need a supported operation"
        )
    amount = float(operation.get("distance_mm", 0))
    radius = positive(selection.get("radius_mm", 1), "radius_mm")
    if not math.isfinite(amount) or amount == 0 or abs(amount) > radius / 2:
        raise ValueError("Offset must be nonzero and at most half the influence radius")
    result = dict(
        status="planned",
        revision=snap["revision"],
        object_id=record["id"],
        point_mm=point,
        affected_vertices=sorted(weights),
        weights={str(i): w for i, w in weights.items()},
        protected_vertices=sorted(set(range(len(record["vertices"]))) - set(weights)),
        protected_objects=sorted(known_ids - {record["id"]}),
        request=request,
        operation=operation,
        broad_change=len(weights) / len(record["vertices"]) > 0.5,
        assumptions=[
            "Instruction is recorded; the explicit signed normal offset is the executed operation.",
            "Surface selection follows mesh edges; volume guides select through the object.",
            "Topology and self-intersection correctness require further inspection.",
        ],
        validation=[
            "Nonzero measured displacement",
            "Exact preservation of unselected local vertices",
            "Unchanged topology and unrelated object snapshots",
        ],
    )
    result["plan_id"] = digest(result)
    return result


def annotate(request):
    snap = snapshot()
    _check_revision(request, snap)
    # Use the same strict target validation as editing.
    planned = plan(request)
    state = _state()
    annotations = state.setdefault("annotations", [])
    if len(annotations) >= 100:
        raise ValueError("Annotation limit reached; delete an annotation first")
    annotation = dict(id=uuid.uuid4().hex, **request)
    annotations.append(annotation)
    _save(state)
    return dict(annotation=annotation, plan=planned)


def comment(request):
    """Persist a revision-bound surface comment without guessing an operation."""
    snap = snapshot()
    _check_revision(request, snap)
    if _state().get("pending"):
        raise ValueError("Accept or undo the pending edit before adding a comment")

    instruction = request.get("instruction", "").strip()
    if not instruction or len(instruction) > 2000:
        raise ValueError("Attach a comment (1–2000 characters)")
    selection = request.get("selection", {})
    if selection.get("type") != "surface":
        raise ValueError("Spatial comments currently require a visible surface pin")
    if selection.get("coordinate_space") != "BLENDER_WORLD_MM_Z_UP":
        raise ValueError("Selection must use Blender world millimetres, Z-up")

    obj = _object(selection.get("object_id"))
    if obj.get("blender_core_marker"):
        raise ValueError("A guide cannot receive a model-change comment")
    record = next(
        (o for o in snap["objects"] if o["id"] == selection.get("object_id")),
        None,
    )
    if record is None or not record["triangles"]:
        raise ValueError("The selected model surface no longer exists; select again")

    point, weights = surface_region(
        record["vertices"],
        record["triangles"],
        selection.get("triangle_index"),
        selection.get("barycentric"),
        selection.get("radius_mm"),
    )
    if not weights:
        raise ValueError("No vertices inside the commented region; enlarge it")

    normalized_selection = dict(
        type="surface",
        coordinate_space="BLENDER_WORLD_MM_Z_UP",
        object_id=record["id"],
        triangle_index=int(selection["triangle_index"]),
        barycentric=vector(selection["barycentric"], "barycentric"),
        point_mm=point,
        radius_mm=positive(selection["radius_mm"], "radius_mm"),
    )
    annotation = dict(
        id=uuid.uuid4().hex,
        kind="spatial_comment",
        status="open",
        revision=snap["revision"],
        instruction=instruction,
        target=dict(object_id=record["id"], object_name=record["name"]),
        selection=normalized_selection,
        region=dict(
            method="surface_geodesic_radius",
            affected_vertex_count=len(weights),
        ),
    )
    state = _state()
    annotations = state.setdefault("annotations", [])
    if len(annotations) >= 100:
        raise ValueError("Annotation limit reached; delete an annotation first")
    annotations.append(annotation)
    _save(state)
    return dict(
        annotation=annotation,
        region=dict(
            object_id=record["id"],
            point_mm=point,
            affected_vertices=sorted(weights),
        ),
    )


def apply(request):
    planned = plan(request["request"])
    if request.get("plan_id") != planned["plan_id"]:
        raise ValueError("Plan changed; preview the affected region again")
    if request.get("confirm") is not True or (
        planned["broad_change"] and request.get("confirm_broad") is not True
    ):
        raise ValueError(
            "Confirm the affected region and any broad change before execution"
        )
    obj = _object(planned["object_id"])
    before = snapshot()
    _assert_response_fits(before)
    original = obj.data
    # Original mesh is the checkpoint; editing a copy leaves it intact, including attributes.
    candidate = original.copy()
    candidate.use_fake_user = False
    original_fake_user = bool(original.use_fake_user)
    original.use_fake_user = True
    checkpoint = dict(
        id=uuid.uuid4().hex,
        object_id=planned["object_id"],
        original_mesh=original.name,
        original_fake_user=original_fake_user,
        before_revision=before["revision"],
        plan=planned,
    )
    state = _state()
    checkpoint["status"] = "running"
    state["pending"] = checkpoint
    _save(state)
    try:
        normals = obj.matrix_world.to_3x3().inverted().transposed()
        inverse = obj.matrix_world.inverted().to_3x3()
        factor = _factor()
        amount = planned["operation"]["distance_mm"]
        changed = []
        displacement_errors = []
        displacement_tolerance = max(1e-4, abs(float(amount)) * 0.005)
        for key, weight in planned["weights"].items():
            i = int(key)
            normal = (normals @ original.vertices[i].normal).normalized()
            delta = inverse @ (normal * (float(amount) * weight / factor))
            candidate.vertices[i].co += delta
            actual_world_mm = (
                obj.matrix_world.to_3x3()
                @ (candidate.vertices[i].co - original.vertices[i].co)
            ) * factor
            expected_world_mm = normal * (float(amount) * float(weight))
            changed.append(actual_world_mm.length)
            displacement_errors.append((actual_world_mm - expected_world_mm).length)
        candidate.update()
        obj.data = candidate
        bpy.context.view_layer.update()
        after = snapshot()
        for a, b in zip(before["objects"], after["objects"]):
            if a["id"] != planned["object_id"] and a != b:
                raise RuntimeError(f'Unexpected change to protected object {a["name"]}')
        if [o["id"] for o in before["objects"]] != [o["id"] for o in after["objects"]]:
            raise RuntimeError("Unexpected object inventory change")
        for i in planned["protected_vertices"]:
            if candidate.vertices[i].co != original.vertices[i].co:
                raise RuntimeError("Protected geometry changed")
        target_after = next(
            o for o in after["objects"] if o["id"] == planned["object_id"]
        )
        target_before = next(
            o for o in before["objects"] if o["id"] == planned["object_id"]
        )
        if (
            target_after["triangles"] != target_before["triangles"]
            or max(changed, default=0) <= 1e-7
            or max(displacement_errors, default=float("inf")) > displacement_tolerance
        ):
            raise RuntimeError(
                "Topology changed, no measurable displacement occurred, or displacement exceeded tolerance"
            )
        checkpoint.update(
            status="verified",
            after_revision=after["revision"],
            candidate_mesh=candidate.name,
            validation=dict(
                preservation="PASS",
                displacement="PASS",
                max_displacement_mm=max(changed),
                max_displacement_error_mm=max(displacement_errors, default=0),
                displacement_tolerance_mm=displacement_tolerance,
                topology_unchanged="PASS",
                self_intersection="BLOCKED",
                instruction_semantics="BLOCKED",
            ),
        )
        state["pending"] = checkpoint
        _save(state)
        response = dict(status="review", checkpoint=checkpoint, scene=snapshot())
        _assert_response_fits(response)
        return response
    except Exception:
        obj.data = original
        original.use_fake_user = original_fake_user
        bpy.data.meshes.remove(candidate)
        state.pop("pending", None)
        _save(state)
        raise


def _has_failed_validation(checkpoint):
    validation = checkpoint.get("validation", {})
    return any(value == "FAIL" for value in validation.values())


def finish(request, undo=False):
    state = _state()
    checkpoint = state.get("pending")
    if not checkpoint:
        if not undo or not state.get("history"):
            raise ValueError("No recoverable edit")
        checkpoint = next(
            (h for h in reversed(state["history"]) if h["status"] == "accepted"), None
        )
        if checkpoint is None:
            raise ValueError("Latest edit is already restored")
    snap = snapshot()
    _check_revision(request, snap)
    if snap["revision"] != checkpoint.get("after_revision"):
        raise ValueError(
            "Scene changed after edit; automatic restoration would overwrite newer work"
        )
    if undo and checkpoint.get("kind") == "build":
        obj = _object(checkpoint["object_id"])
        mesh = obj.data
        # Unlink temporarily so failed restoration verification can restore the object.
        collections = list(obj.users_collection)
        for collection in collections:
            collection.objects.unlink(obj)
        try:
            if snapshot()["revision"] != checkpoint["before_revision"]:
                raise ValueError("Protected scene changed; restoration aborted")
        except Exception:
            for collection in collections:
                collection.objects.link(obj)
            raise
        bpy.data.objects.remove(obj)
        if mesh.users == 0:
            bpy.data.meshes.remove(mesh)
        checkpoint["status"] = "restored"
    elif undo:
        obj = _object(checkpoint["object_id"])
        original = bpy.data.meshes.get(checkpoint["original_mesh"])
        if original is None:
            raise ValueError("Checkpoint mesh is missing")
        candidate = obj.data
        obj.data = original
        try:
            restored = snapshot()
            if restored["revision"] != checkpoint["before_revision"]:
                raise ValueError("Checkpoint no longer matches; restoration aborted")
        except Exception:
            obj.data = candidate
            raise
        checkpoint["status"] = "restored"
        original.use_fake_user = checkpoint.get("original_fake_user", False)
        if candidate.users == 0:
            bpy.data.meshes.remove(candidate)
    else:
        if _has_failed_validation(checkpoint):
            raise ValueError("Cannot accept a checkpoint with failed validation gates")
        checkpoint["status"] = "accepted"
    if state.get("pending"):
        state.setdefault("history", []).append(checkpoint)
    state.pop("pending", None)
    _save(state)
    return snapshot()


def marker(request):
    snap = snapshot()
    _check_revision(request, snap)
    if _state().get("pending"):
        raise ValueError("Finish the pending edit before registering guides")
    obj = _object(request["object_id"])
    kind = request["kind"]
    if (
        kind not in {"box", "sphere", "path"}
        or (kind == "path" and obj.type != "CURVE")
        or (kind != "path" and obj.type != "MESH")
    ):
        raise ValueError("Use a mesh box/sphere or a polyline curve guide")
    if request.get("role") != (
        "operation_path" if kind == "path" else "selection_boundary"
    ):
        raise ValueError(
            "Box/sphere guides are selection boundaries; curves are operation paths. Cutting tools are unsupported"
        )
    if kind == "path" and (
        not obj.data.splines
        or any(s.type != "POLY" or len(s.points) < 2 for s in obj.data.splines)
    ):
        raise ValueError("Path guides require polyline curves with at least two points")
    if not obj.get("blender_core_marker"):
        obj["blender_core_marker_previous"] = json.dumps(
            dict(display_type=obj.display_type, hide_render=obj.hide_render)
        )
    obj["blender_core_marker"] = kind
    obj["blender_core_marker_role"] = request["role"]
    obj.display_type = "WIRE"
    obj.hide_render = True
    return snapshot()


def dispatch(action, request):
    if action == "snapshot":
        result = snapshot()
        _assert_response_fits(result)
        return result
    if action == "build_plan":
        from .planner import make_plan

        return make_plan(request)
    if action == "build":
        from .build import execute

        return execute(request)
    if action == "plan":
        return plan(request)
    if action == "annotate":
        return annotate(request)
    if action == "comment":
        return comment(request)
    if action == "apply":
        return apply(request)
    if action == "accept":
        result = finish(request)
        _assert_response_fits(result)
        return result
    if action == "undo":
        return finish(request, undo=True)
    if action == "marker":
        return marker(request)
    if action == "unmarker":
        snap = snapshot()
        _check_revision(request, snap)
        if snap["pending"]:
            raise ValueError("Finish the pending edit first")
        obj = _object(request["object_id"])
        if not obj.get("blender_core_marker"):
            raise ValueError("Object is not a registered guide")
        previous = json.loads(obj.get("blender_core_marker_previous", "{}"))
        obj.display_type = previous.get("display_type", "TEXTURED")
        obj.hide_render = previous.get("hide_render", False)
        for key in (
            "blender_core_marker",
            "blender_core_marker_role",
            "blender_core_marker_previous",
        ):
            if key in obj:
                del obj[key]
        return snapshot()
    if action == "delete_annotation":
        state = _state()
        state["annotations"] = [
            a for a in state.get("annotations", []) if a["id"] != request["id"]
        ]
        _save(state)
        return snapshot()
    if action == "export":
        snap = snapshot()
        _check_revision(request, snap)
        if snap["pending"]:
            raise ValueError("Accept or undo the preview before export")
        # Explicit geometry-only export, derived from evaluated Blender meshes in world mm.
        objects = [
            o
            for o in snap["objects"]
            if o["triangles"]
            and (request.get("include_markers") is True or not o["marker"])
        ]
        if not objects:
            raise ValueError("No model geometry to export")
        return dict(revision=snap["revision"], unit="mm", objects=objects)
    raise ValueError(f"Unsupported modeling action: {action}")
