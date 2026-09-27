"""Run only in an isolated Blender: blender -b --factory-startup --python-exit-code 1 --python ..."""

import os
import sys
import json
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
import bpy
from mathutils import Vector
from blender_core.modeling.scene import dispatch, snapshot, _state

# This fixture is a separate headless process, never the user's live scene.
bpy.ops.object.select_all(action="SELECT")
bpy.ops.object.delete(use_global=False)
bpy.context.scene.unit_settings.scale_length = 0.001
bpy.ops.mesh.primitive_grid_add(x_subdivisions=12, y_subdivisions=12, size=20)
target = bpy.context.object
target.name = "Transformed target"
target.location = (7, -3, 2)
target.rotation_euler = (0.3, 0.2, 0.4)
target.scale = (1.3, 0.8, 1.1)
bpy.ops.mesh.primitive_cube_add(size=2, location=(30, 0, 0))
protected = bpy.context.object
protected.name = "Protected attachment"
snap = snapshot()
record = next(o for o in snap["objects"] if o["name"] == target.name)
uid = record["id"]
tri = record["triangles"][len(record["triangles"]) // 2]
# Verify exact Blender world transform contract against independently computed values.
assert (
    Vector(record["vertices"][tri[0]])
    == target.matrix_world @ target.data.vertices[tri[0]].co
)
request = dict(
    revision=snap["revision"],
    instruction="Offset a local patch, preserve attachment",
    operation=dict(type="surface_offset", distance_mm=0.2),
    selection=dict(
        type="surface",
        object_id=uid,
        coordinate_space="BLENDER_WORLD_MM_Z_UP",
        triangle_index=len(record["triangles"]) // 2,
        barycentric=[1 / 3] * 3,
        radius_mm=5,
        protected_vertices=[tri[0]],
    ),
)
annotated = dispatch("annotate", request)
plan = annotated["plan"]
assert tri[0] not in plan["affected_vertices"]
assert len(plan["affected_vertices"]) < len(target.data.vertices)
assert snapshot()["annotations"][0]["instruction"] == request["instruction"]
commented = dispatch(
    "comment",
    dict(
        revision=snapshot()["revision"],
        instruction="Make this exact region wider; preserve the attachment",
        selection=dict(
            type="surface",
            object_id=uid,
            coordinate_space="BLENDER_WORLD_MM_Z_UP",
            triangle_index=len(record["triangles"]) // 2,
            barycentric=[1 / 3] * 3,
            radius_mm=5,
        ),
    ),
)
assert commented["annotation"]["kind"] == "spatial_comment"
assert commented["annotation"]["target"]["object_name"] == target.name
assert len(commented["annotation"]["selection"]["point_mm"]) == 3
assert commented["region"]["affected_vertices"]
preview = dispatch(
    "apply",
    dict(request=request, plan_id=plan["plan_id"], confirm=True, confirm_broad=True),
)
assert preview["checkpoint"]["validation"]["preservation"] == "PASS"
assert 0 < preview["checkpoint"]["validation"]["max_displacement_mm"] <= 0.201
assert preview["scene"]["revision"] != snap["revision"]
# Independent expected displacement: the fixture began as a flat XY grid, so
# its world normal is the known Euler rotation of +Z despite nonuniform scale.
after_record = next(o for o in preview["scene"]["objects"] if o["id"] == uid)
fixture_normal = target.rotation_euler.to_matrix() @ Vector((0, 0, 1))
for index, weight in plan["weights"].items():
    index = int(index)
    observed = Vector(after_record["vertices"][index]) - Vector(
        record["vertices"][index]
    )
    expected = fixture_normal * (0.2 * weight)
    assert (observed - expected).length < 0.001

assert next(
    o for o in preview["scene"]["objects"] if o["name"] == protected.name
) == next(o for o in snap["objects"] if o["name"] == protected.name)
# Recoverable checkpoint and annotation survive saving/reopening the task-owned file.
out = Path(os.environ.get("MODELING_TEST_OUTPUT", "/tmp/blender-core-modeling-test"))
out.mkdir(parents=True, exist_ok=True)
bpy.ops.wm.save_as_mainfile(filepath=str(out / "fixture.blend"))
bpy.ops.wm.open_mainfile(filepath=str(out / "fixture.blend"))
restored = dispatch("undo", {"revision": snapshot()["revision"]})
assert restored["revision"] == snap["revision"]
assert len(restored["annotations"]) == 2
# Accepted edits remain recoverable.
plan = dispatch("plan", request)
preview = dispatch(
    "apply",
    dict(request=request, plan_id=plan["plan_id"], confirm=True, confirm_broad=True),
)
accepted = dispatch("accept", {"revision": preview["scene"]["revision"]})
assert accepted["history"][-1]["status"] == "accepted"
restored = dispatch("undo", {"revision": accepted["revision"]})
assert restored["revision"] == snap["revision"]
# Geometry/topology changes invalidate old picks.
target = bpy.data.objects["Transformed target"]
target.data.vertices[0].co.x += 0.1
try:
    dispatch("plan", request)
except ValueError as exc:
    assert "Stale" in str(exc)
else:
    raise AssertionError("Stale selection was accepted")
target.data.vertices[0].co.x -= 0.1
# Marker volumes use their transformed local coordinates and are omitted from export.
bpy.ops.mesh.primitive_cube_add(size=10, location=(7, -3, 2))
box = bpy.context.object
box.name = "Guide box"
box.rotation_euler = (0, 0, 0.5)
snap = snapshot()
box_id = next(o["id"] for o in snap["objects"] if o["name"] == box.name)
snap = dispatch(
    "marker",
    dict(
        revision=snap["revision"],
        object_id=box_id,
        kind="box",
        role="selection_boundary",
    ),
)
request["revision"] = snap["revision"]
request["selection"] = dict(
    type="markers",
    object_id=uid,
    coordinate_space="BLENDER_WORLD_MM_Z_UP",
    marker_ids=[box_id],
    radius_mm=5,
)
plan = dispatch("plan", request)
assert plan["affected_vertices"]
assert box.hide_render
assert all(
    o["id"] != box_id
    for o in dispatch("export", dict(revision=snap["revision"]))["objects"]
)
# Sphere and polyline guides share selection semantics.
bpy.ops.mesh.primitive_uv_sphere_add(radius=5, location=(7, -3, 2))
sphere = bpy.context.object
sphere.name = "Guide sphere"
snap = snapshot()
sphere_id = next(o["id"] for o in snap["objects"] if o["name"] == sphere.name)
snap = dispatch(
    "marker",
    dict(
        revision=snap["revision"],
        object_id=sphere_id,
        kind="sphere",
        role="selection_boundary",
    ),
)
curve = bpy.data.curves.new("Guide path", "CURVE")
curve.dimensions = "3D"
spline = curve.splines.new("POLY")
spline.points.add(1)
spline.points[0].co = (0, -3, 2, 1)
spline.points[1].co = (14, -3, 2, 1)
path = bpy.data.objects.new("Guide path", curve)
bpy.context.collection.objects.link(path)
snap = snapshot()
path_id = next(o["id"] for o in snap["objects"] if o["name"] == path.name)
snap = dispatch(
    "marker",
    dict(
        revision=snap["revision"], object_id=path_id, kind="path", role="operation_path"
    ),
)
for guides in [[sphere_id], [path_id], [sphere_id, box_id, path_id]]:
    request["revision"] = snap["revision"]
    request["selection"]["marker_ids"] = guides
    assert dispatch("plan", request)["affected_vertices"]
# Real rendered evidence, with guides excluded by hide_render.
bpy.ops.object.camera_add(location=(35, -45, 40))
camera = bpy.context.object
camera.rotation_euler = (
    (Vector((7, -3, 2)) - camera.location).to_track_quat("-Z", "Y").to_euler()
)
bpy.context.scene.camera = camera
bpy.ops.object.light_add(type="AREA", location=(5, -5, 30))
bpy.context.object.data.energy = 1000
scene = bpy.context.scene
scene.render.engine = "CYCLES"
scene.cycles.samples = 4
scene.render.resolution_x = 320
scene.render.resolution_y = 240
scene.render.resolution_percentage = 100
scene.render.filepath = str(out / "evidence.png")
bpy.ops.render.render(write_still=True)
assert (out / "evidence.png").stat().st_size > 100
print(
    "MODELING_INTEGRATION_PASS: transformed mesh, preservation, stale picks, annotations, save/reload checkpoint, accept/undo, box/sphere/path guides, marker-free export, actual render"
)
# Structured construction uses the same live bridge dispatch and recoverable review state.
from blender_core.modeling.planner import make_plan

for technique in ["box", "sphere", "cylinder"]:
    before = snapshot()
    plan = make_plan(
        dict(
            description="Measured " + technique,
            technique=technique,
            dimensions_mm=[10, 10, 20],
        )
    )
    result = dispatch(
        "build", dict(revision=before["revision"], plan=plan, confirm_assumptions=True)
    )
    assert result["checkpoint"]["validation"]["dimensions"] == "PASS", result[
        "checkpoint"
    ]["validation"]
    assert result["checkpoint"]["validation"]["preservation"] == "PASS"
    assert result["checkpoint"]["validation"]["closed_edges"] == "PASS"
    assert result["checkpoint"]["render"]["png"].startswith("data:image/png;base64,")
    restored = dispatch("undo", dict(revision=result["scene"]["revision"]))
    assert restored["revision"] == before["revision"]
# Transparent input is actual image evidence; revolve compared against an actual rendered silhouette.
import base64

# Read a fixture PNG generated by the host test launcher.
reference_file = os.environ.get("MODELING_REFERENCE_FIXTURE")
if not reference_file:
    import numpy as np

    fixture = bpy.data.images.new(
        "Analytic silhouette test fixture", width=64, height=128, alpha=True
    )
    pixels = np.zeros((128, 64, 4), dtype=float)
    pixels[4:124, 12:52, :] = 1
    fixture.pixels = pixels.ravel().tolist()
    fixture.filepath_raw = str(out / "reference-fixture.png")
    fixture.file_format = "PNG"
    fixture.save()
    reference_file = fixture.filepath_raw
    bpy.data.images.remove(fixture)
if reference_file:
    reference = (
        "data:image/png;base64,"
        + base64.b64encode(Path(reference_file).read_bytes()).decode()
    )
    before = snapshot()
    plan = make_plan(
        dict(
            description="Rotational silhouette",
            technique="reference_revolve",
            dimensions_mm=[10, 10, 20],
            reference=reference,
            max_iterations=3,
            max_seconds=20,
        )
    )
    result = dispatch(
        "build", dict(revision=before["revision"], plan=plan, confirm_assumptions=True)
    )
    assert result["checkpoint"]["validation"]["silhouette_iou"] > 0.90, result[
        "checkpoint"
    ]["validation"]
    assert 1 <= len(result["checkpoint"]["attempts"]) <= 3
    assert result["checkpoint"]["validation"]["closed_edges"] == "PASS"
    Path(out / "reference-result.json").write_text(
        json.dumps(result["checkpoint"], indent=2)
    )
    dispatch("undo", dict(revision=result["scene"]["revision"]))
else:
    raise AssertionError("Reference integration fixture is required")
print(
    "BUILD_INTEGRATION_PASS: primitives, dimensions, actual render, reference revolve, silhouette comparison, bounded refinement, construction undo"
)
# Rejected edits cannot damage the current scene or make stale restoration overwrite user work.
snap = snapshot()
target = bpy.data.objects["Transformed target"]
record = next(o for o in snap["objects"] if o["name"] == target.name)
request = dict(
    revision=snap["revision"],
    instruction="Protected test",
    operation=dict(type="surface_offset", distance_mm=0.2),
    selection=dict(
        type="surface",
        object_id=record["id"],
        coordinate_space="BLENDER_WORLD_MM_Z_UP",
        triangle_index=80,
        barycentric=[1 / 3] * 3,
        radius_mm=5,
    ),
)
plan = dispatch("plan", request)
try:
    dispatch("apply", dict(request=request, plan_id=plan["plan_id"], confirm=False))
except ValueError:
    pass
else:
    raise AssertionError("Unconfirmed mutation executed")
assert snapshot()["revision"] == snap["revision"]
preview = dispatch(
    "apply",
    dict(request=request, plan_id=plan["plan_id"], confirm=True, confirm_broad=True),
)
protected = bpy.data.objects["Protected attachment"]
protected.location.x += 1
try:
    dispatch("undo", dict(revision=snapshot()["revision"]))
except ValueError as exc:
    assert "changed" in str(exc)
else:
    raise AssertionError("Restoration overwrote a newer scene change")
protected.location.x -= 1
dispatch("undo", dict(revision=snapshot()["revision"]))
# Topology and duplicate object identity cannot silently reuse a selection.
snap = snapshot()
request["revision"] = snap["revision"]
target.data.vertices.add(1)
target.data.update()
try:
    dispatch("plan", request)
except ValueError as exc:
    assert "Stale" in str(exc)
else:
    raise AssertionError("Topology change did not invalidate target")
clone = target.copy()
clone.data = target.data.copy()
bpy.context.scene.collection.objects.link(clone)
snap = snapshot()
assert len({o["id"] for o in snap["objects"]}) == len(snap["objects"])
assert target["blender_core_id"] == request["selection"]["object_id"]
assert clone["blender_core_id"] != target["blender_core_id"]
# Modifier output is previewed, but never falsely mapped to source vertex indices.
modifier = target.modifiers.new("Subdivision", "SUBSURF")
modifier.levels = 1
snap = snapshot()
request["revision"] = snap["revision"]
try:
    dispatch("plan", request)
except ValueError as exc:
    assert "modifiers" in str(exc)
else:
    raise AssertionError(
        "Evaluated modifier vertices accepted as editable source vertices"
    )
print(
    "FAILURE_INTEGRATION_PASS: confirmation, stale undo, topology invalidation, duplicate IDs, modifier blocker"
)
# Guide registration itself is reversible and restores render/export membership.
snap = snapshot()
box = bpy.data.objects["Guide box"]
snap = dispatch(
    "unmarker", dict(revision=snap["revision"], object_id=box["blender_core_id"])
)
assert not box.get("blender_core_marker") and not box.hide_render
assert any(
    o["id"] == box["blender_core_id"]
    for o in dispatch("export", dict(revision=snap["revision"]))["objects"]
)
print("GUIDE_RESTORE_PASS")
# The same 10 mm request must not become 10 Blender metres at scale_length=1.
bpy.context.scene.unit_settings.scale_length = 1.0
before = snapshot()
plan = make_plan(
    dict(
        description="Ten millimetre calibration box",
        technique="box",
        dimensions_mm=[10, 10, 10],
    )
)
result = dispatch(
    "build", dict(revision=before["revision"], plan=plan, confirm_assumptions=True)
)
assert result["checkpoint"]["validation"]["dimensions"] == "PASS"
assert all(
    abs(value - 10) < 0.0001
    for value in result["checkpoint"]["validation"]["dimensions_mm"]
)
dispatch("undo", dict(revision=result["scene"]["revision"]))
print("METRE_SCENE_CALIBRATION_PASS")

# Reject acceptance when actual measured dimensions fail their requested tolerance.
bpy.context.scene.unit_settings.scale_length = 0.001
before = snapshot()
plan = make_plan(
    dict(
        description="Strict tolerance box",
        technique="box",
        dimensions_mm=[10.123456789, 10.123456789, 20.123456789],
        tolerance_mm=1e-12,
    )
)
result = dispatch(
    "build", dict(revision=before["revision"], plan=plan, confirm_assumptions=True)
)
assert result["checkpoint"]["validation"]["dimensions"] == "FAIL"
try:
    dispatch("accept", dict(revision=result["scene"]["revision"]))
except ValueError:
    pass
else:
    raise AssertionError("A build with failed measured dimensions was accepted")
assert snapshot()["pending"] is not None
assert (
    dispatch("undo", dict(revision=snapshot()["revision"]))["revision"]
    == before["revision"]
)

# UV edits must invalidate both planned selections and undo, without losing newer work.
bpy.ops.mesh.primitive_grid_add(
    x_subdivisions=8, y_subdivisions=8, size=10, location=(50, 0, 0)
)
attribute_target = bpy.context.object
attribute_target.name = "Attribute preservation fixture"
if not attribute_target.data.uv_layers:
    attribute_target.data.uv_layers.new(name="UVMap")
attribute_target.data.uv_layers.active.data[0].uv = (0.25, 0.25)
snap = snapshot()
record = next(o for o in snap["objects"] if o["name"] == attribute_target.name)
request = dict(
    revision=snap["revision"],
    instruction="Offset while preserving UVs",
    operation=dict(type="surface_offset", distance_mm=0.2),
    selection=dict(
        type="surface",
        object_id=record["id"],
        coordinate_space="BLENDER_WORLD_MM_Z_UP",
        triangle_index=30,
        barycentric=[1 / 3] * 3,
        radius_mm=4,
    ),
)
attribute_target.data.uv_layers.active.data[0].uv = (0.5, 0.25)
try:
    dispatch("plan", request)
except ValueError as exc:
    assert "Stale" in str(exc)
else:
    raise AssertionError("UV edits did not invalidate the selection revision")
attribute_target.data.uv_layers.active.data[0].uv = (0.25, 0.25)
request["revision"] = snapshot()["revision"]
planned = dispatch("plan", request)
original_fake = attribute_target.data.use_fake_user
preview = dispatch(
    "apply",
    dict(request=request, plan_id=planned["plan_id"], confirm=True, confirm_broad=True),
)
candidate = attribute_target.data
candidate.uv_layers.active.data[0].uv = (0.5, 0.25)
try:
    dispatch("undo", dict(revision=snapshot()["revision"]))
except ValueError:
    pass
else:
    raise AssertionError("Undo overwrote a newer UV edit")
assert attribute_target.data == candidate
assert tuple(candidate.uv_layers.active.data[0].uv) == (0.5, 0.25)
candidate.uv_layers.active.data[0].uv = (0.25, 0.25)
dispatch("undo", dict(revision=snapshot()["revision"]))
assert attribute_target.data.use_fake_user == original_fake
print(
    "REVIEW_REGRESSIONS_PASS: failed dimensional gate acceptance, UV revision/undo protection, original mesh retention flag"
)

# A serialization failure after real mutation must not escape with committed geometry.
from blender_core.modeling import scene as scene_module
from blender_core.mcp.bridge_protocol import BridgeProtocolError

real_budget_check = scene_module._assert_response_fits


def reject_mutated_response(value):
    if isinstance(value, dict) and value.get("checkpoint") is not None:
        raise BridgeProtocolError("Injected oversized mutation reply")
    return real_budget_check(value)


before = snapshot()
request["revision"] = before["revision"]
planned = dispatch("plan", request)
meshes_before = len(bpy.data.meshes)
scene_module._assert_response_fits = reject_mutated_response
try:
    try:
        dispatch(
            "apply",
            dict(
                request=request,
                plan_id=planned["plan_id"],
                confirm=True,
                confirm_broad=True,
            ),
        )
    except BridgeProtocolError as exc:
        assert "oversized" in str(exc)
    else:
        raise AssertionError("Response-budget failure was not exercised")
finally:
    scene_module._assert_response_fits = real_budget_check
assert snapshot()["revision"] == before["revision"]
assert snapshot()["pending"] is None
assert len(bpy.data.meshes) == meshes_before

plan = make_plan(
    dict(description="Reply budget box", technique="box", dimensions_mm=[10, 10, 20])
)
scene_module._assert_response_fits = reject_mutated_response
try:
    try:
        dispatch(
            "build",
            dict(revision=before["revision"], plan=plan, confirm_assumptions=True),
        )
    except BridgeProtocolError as exc:
        assert "oversized" in str(exc)
    else:
        raise AssertionError("Build response-budget failure was not exercised")
finally:
    scene_module._assert_response_fits = real_budget_check
assert snapshot()["revision"] == before["revision"]
assert snapshot()["pending"] is None
assert len(bpy.data.meshes) == meshes_before
print(
    "OVERSIZED_REPLY_ROLLBACK_PASS: edit and build serialization failure leaves no mutation or candidate mesh"
)
