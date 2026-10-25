"""Geometry, approval, import and measured-comparison regressions for print assembly."""

from copy import deepcopy
import json
from pathlib import Path
import shutil
import zipfile

import numpy as np
import pytest
import trimesh

from blender_core.print_assembly.analysis import checked_mesh, orientation_candidates
from blender_core.print_assembly.spec import normalize
from blender_core.print_assembly.slicing import compare, parse_header, slice_stl, validate_profiles
from blender_core.print_assembly.threemf import read_solids, write_assembly, CORE
from blender_core.print_assembly.workflow import prepare, export_approved
from blender_core.print_assembly.search import search, coupon
from blender_core.print_assembly.profiles import resolve_profile


BLENDER = shutil.which("blender") or "/Applications/Blender.app/Contents/MacOS/Blender"
REAL_BLENDER = pytest.mark.skipif(not Path(BLENDER).is_file(), reason="Blender is unavailable")
BAMBU = Path("/Applications/BambuStudio.app/Contents/MacOS/BambuStudio")
PROFILE_ROOT = Path("/Applications/BambuStudio.app/Contents/Resources/profiles/BBL")


@pytest.fixture
def request_spec(tmp_path):
    mesh = trimesh.creation.box(extents=[40, 30, 24])
    mesh.export(tmp_path / "source.stl")
    return dict(sources=[dict(id="block", path=str(tmp_path / "source.stl"))],
                cuts=[dict(source="block", origin_mm=[0, 0, 0], normal=[0, 0, 1])],
                connector=dict(kind="integral_pins", radius_mm=2, engagement_mm=4, root_mm=3, radial_clearance_mm=.15,
                               axial_clearance_mm=.25, min_wall_mm=1.2, count=2))


@pytest.mark.parametrize("field,value", [("radius_mm", float("nan")), ("radial_clearance_mm", -.1),
                                         ("engagement_mm", 0), ("count", True), ("count", 5), ("min_wall_mm", float("inf"))])
def test_bad_connectors_rejected(request_spec, field, value):
    request_spec["connector"][field] = value
    with pytest.raises(ValueError):
        normalize(request_spec)


def test_spec_requires_finite_plane_and_explicit_clearance(request_spec):
    request_spec["cuts"][0]["normal"] = [0, 0, 0]
    with pytest.raises(ValueError, match="nonzero"):
        normalize(request_spec)
    request_spec["cuts"][0]["normal"] = [0, 0, 2]
    del request_spec["connector"]["radial_clearance_mm"]
    with pytest.raises(ValueError):
        normalize(request_spec)


def test_invalid_open_and_disconnected_meshes(tmp_path):
    mesh = trimesh.creation.box()
    open_mesh = trimesh.Trimesh(vertices=mesh.vertices, faces=mesh.faces[:-1])
    open_mesh.export(tmp_path / "open.stl")
    with pytest.raises(ValueError, match="closed"):
        checked_mesh(tmp_path / "open.stl")
    second = mesh.copy()
    second.apply_translation([3, 0, 0])
    trimesh.util.concatenate([mesh, second]).export(tmp_path / "two.stl")
    with pytest.raises(ValueError, match="connected"):
        checked_mesh(tmp_path / "two.stl")


def test_orientations_are_applied_invertible_and_do_not_count_bed_as_support():
    mesh = trimesh.creation.box(extents=[40, 30, 24])
    for orientation in orientation_candidates(mesh):
        copy = mesh.copy()
        copy.apply_transform(orientation["transform"])
        assert copy.bounds[0, 2] == pytest.approx(0)
        assert orientation["heuristic_overhang_area_mm2"] == pytest.approx(0)
        copy.apply_transform(orientation["inverse_transform"])
        assert np.allclose(copy.vertices, mesh.vertices)


def make_3mf(path, *, unit="millimeter", paint=False, mixed=False, component=False, duplicate=False):
    mesh = trimesh.creation.box()
    vertices = "".join(f'<vertex x="{x}" y="{y}" z="{z}"/>' for x, y, z in mesh.vertices)
    triangles = "".join(f'<triangle v1="{a}" v2="{b}" v3="{c}" p1="{int(mixed and i == 0)}"' + (' paint_color="1"' if paint else '') + '/>' for i, (a, b, c) in enumerate(mesh.faces))
    mesh_xml = f'<mesh><vertices>{vertices}</vertices><triangles>{triangles}</triangles></mesh>'
    objects = f'<object id="2" name="red-solid" pid="1" pindex="0">{mesh_xml}</object>'
    build_id = "2"
    if component:
        objects += '<object id="3"><components><component objectid="2" transform="1 0 0 0 1 0 0 0 1 2 0 0"/></components></object>'
        build_id = "3"
    model = f'<model xmlns="{CORE}" unit="{unit}"><resources><basematerials id="1"><base name="red" displaycolor="#FF0000"/><base name="blue" displaycolor="#0000FF"/></basematerials>{objects}</resources><build><item objectid="{build_id}" transform="1 0 0 0 1 0 0 0 1 3 0 0"/></build></model>'
    with zipfile.ZipFile(path, "w") as z:
        z.writestr("3D/3dmodel.model", model)
        z.writestr("_rels/.rels", '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Target="/3D/3dmodel.model" Id="r0" Type="http://schemas.microsoft.com/3dmanufacturing/2013/01/3dmodel"/></Relationships>')
        if duplicate:
            z.writestr("3d/3dmodel.model", model)


def test_3mf_preserves_units_color_and_nested_transforms(tmp_path):
    path = tmp_path / "color.3mf"
    make_3mf(path, unit="inch", component=True)
    solids = read_solids(path)
    assert len(solids) == 1
    assert solids[0]["color"] == "#FF0000"
    assert np.allclose(solids[0]["mesh"].extents, [25.4] * 3)
    assert solids[0]["mesh"].centroid[0] == pytest.approx(5 * 25.4)


@pytest.mark.parametrize("options,reason", [({"paint": True}, "painted"), ({"mixed": True}, "surface colors"),
                                           ({"duplicate": True}, "duplicate")])
def test_3mf_refuses_silent_color_loss_and_duplicate_paths(tmp_path, options, reason):
    path = tmp_path / "unsupported.3mf"
    make_3mf(path, **options)
    with pytest.raises(ValueError, match=reason):
        read_solids(path)


def test_bambu_extruder_assignments_preserve_part_colors(tmp_path):
    path = tmp_path / "bambu.3mf"
    make_3mf(path)
    with zipfile.ZipFile(path) as original:
        entries = {name: original.read(name) for name in original.namelist()}
    entries["3D/3dmodel.model"] = entries["3D/3dmodel.model"].replace(b' pid="1" pindex="0"', b'')
    entries["Metadata/model_settings.config"] = b'<config><object id="2"><metadata key="extruder" value="1"/></object></config>'
    entries["Metadata/project_settings.config"] = json.dumps(dict(filament_colour=["#12AB34"])).encode()
    with zipfile.ZipFile(path, "w") as z:
        for name, data in entries.items():
            z.writestr(name, data)
    assert read_solids(path)[0]["color"] == "#12AB34"


def measured_record(time, mass):
    return dict(status="PASS", evidence_kind="SLICER_ESTIMATE", profile_fingerprint="same-settings",
                slicer_sha256="same-binary", input_sha256="mesh", gcode=["plate_1.gcode"], time_s=time, filament_g=mass)


def test_slice_comparison_sums_parts_and_keeps_negative_savings(request_spec):
    objective = normalize(request_spec)["objective"]
    comparison = compare([measured_record(1000, 100)], [measured_record(600, 40), measured_record(600, 40)], objective)
    assert comparison["status"] == "PASS"
    assert comparison["recommend_split"] is False
    assert comparison["comparisons"][0]["savings_percent"]["time_s"] == -20
    assert comparison["candidate_totals"]["filament_g"] == 80
    assert comparison["support_savings_gate"] == "BLOCKED"


def test_slice_comparison_requires_better_than_best_whole_alternative(request_spec):
    objective = normalize(request_spec)["objective"]
    result = compare([measured_record(1000, 100), measured_record(600, 50)], [measured_record(400, 30), measured_record(400, 30)], objective)
    assert result["recommend_split"] is False
    assert compare([measured_record(1000, 100)], [measured_record(400, 40), measured_record(400, 40)], objective)["recommend_split"] is True


@pytest.mark.parametrize("changes", [{"status": "SIMULATED"}, {"time_s": 0}, {"filament_g": None},
                                     {"time_s": float("nan")}, {"profile_fingerprint": "different"}, {"gcode": []}])
def test_missing_simulated_or_mismatched_slice_cannot_win(request_spec, changes):
    candidate = measured_record(500, 40)
    candidate.update(changes)
    assert compare([measured_record(1000, 100)], [candidate], normalize(request_spec)["objective"])["status"] == "BLOCKED"


def test_parse_uses_total_time_including_overhead_and_missing_stays_missing():
    values = parse_header('; model printing time: 1m; total estimated time: 7m 2s\n; total filament weight [g] : 2.3, 1.2\n')
    assert values == dict(time_s=422, filament_g=3.5, support_g=None)
    assert parse_header('; model printing time: 1m\n')["time_s"] is None


@REAL_BLENDER
def test_real_split_features_orientation_and_approval_gate(request_spec, tmp_path):
    review = prepare(request_spec, tmp_path / "review", blender_executable=BLENDER)
    assert review["status"] == "AWAITING_REVIEW"
    assert review["fit_gate"] == "BLOCKED"
    assert review["collision_gate"] == "PASS"
    assert review["assembly_connectivity_gate"] == "PASS"
    assert len(review["parts"]) == 2
    assert len(review["joints"][0]["features"]) == 2
    negative, positive = [checked_mesh(p["path"]) for p in review["parts"]]
    assert negative.volume > 40 * 30 * 12
    assert positive.volume < 40 * 30 * 12
    # Independent actual-export checks: both pin tips and both socket floors exist.
    for feature in review["joints"][0]["features"]:
        x, y, _ = feature["center_mm"]
        for mesh, z, radius in ((negative, 4, 2), (positive, 4.25, 2.15)):
            ring = mesh.vertices[np.isclose(mesh.vertices[:, 2], z, atol=1e-4)]
            distances = np.linalg.norm(ring[:, :2] - [x, y], axis=1)
            assert np.count_nonzero(np.isclose(distances, radius, atol=1e-4)) >= 32
    path = tmp_path / "review/review.json"
    with pytest.raises(ValueError, match="Approve"):
        export_approved(path, "wrong", tmp_path / "not-exported")
    assert not (tmp_path / "not-exported").exists()
    result = export_approved(path, review["approval_id"], tmp_path / "approved")
    assert result["status"] == "APPROVED_EXPORT"
    assert len(list((tmp_path / "approved").glob("*.stl"))) == 2
    assembled = read_solids(tmp_path / "approved/assembly.3mf")
    assert len(assembled) == 2
    assert all(s["color"] == "#B0BEC5" for s in assembled)
    tampered = deepcopy(review)
    tampered["fit_gate"] = "PASS"
    (tmp_path / "tampered.json").write_text(json.dumps(tampered))
    with pytest.raises(ValueError, match="Review changed"):
        export_approved(tmp_path / "tampered.json", review["approval_id"], tmp_path / "bad-review")
    changed = Path(review["parts"][0]["print_path"])
    original = changed.read_bytes()
    changed.write_bytes(changed.read_bytes() + b"changed")
    with pytest.raises(ValueError, match="artifact changed"):
        export_approved(path, review["approval_id"], tmp_path / "stale")
    changed.write_bytes(original)
    source = Path(request_spec["sources"][0]["path"])
    source.write_bytes(source.read_bytes() + b"changed")
    with pytest.raises(ValueError, match="Source changed"):
        export_approved(path, review["approval_id"], tmp_path / "changed-source")


@REAL_BLENDER
def test_thin_interface_fails_instead_of_printing_fake_connectors(request_spec, tmp_path):
    request_spec["connector"]["min_wall_mm"] = 20
    with pytest.raises(RuntimeError, match="Preview geometry failed"):
        prepare(request_spec, tmp_path / "thin", blender_executable=BLENDER)
    assert "No connector layout" in (tmp_path / "thin/blender.log").read_text()
    assert not (tmp_path / "thin/review.json").exists()


@REAL_BLENDER
def test_automatic_search_has_no_unmeasured_savings_claim(request_spec, tmp_path):
    request_spec["cuts"] = []
    result = search(request_spec, tmp_path / "search", max_candidates=1, blender_executable=BLENDER)
    assert result["decision"] == "KEEP_INTACT_PENDING_EVIDENCE"
    assert len(result["candidates"]) == 1
    assert result["candidates"][0]["slicer_comparison"]["status"] == "BLOCKED"


@REAL_BLENDER
def test_coupon_runs_the_same_geometry_backend(request_spec, tmp_path):
    review = coupon(request_spec, tmp_path / "coupon", blender_executable=BLENDER)
    assert len(review["parts"]) == 2
    assert review["joints"][0]["parameters"] == normalize(request_spec)["connector"]
    assert review["fit_gate"] == "BLOCKED"


@REAL_BLENDER
def test_loose_dowels_leave_flat_cut_faces_and_export_separate_pins(request_spec, tmp_path):
    request_spec["connector"]["kind"] = "loose_dowels"
    review = prepare(request_spec, tmp_path / "loose", blender_executable=BLENDER)
    assert len(review["parts"]) == 4
    assert review["assembly_connectivity_gate"] == "PASS"
    assert review["collision_gate"] == "PASS"
    negative, positive = [checked_mesh(p["path"]) for p in review["parts"][:2]]
    assert negative.bounds[1, 2] == pytest.approx(0)
    assert positive.bounds[0, 2] == pytest.approx(0)
    assert negative.volume < 40 * 30 * 12
    for p in review["parts"][2:]:
        pin = checked_mesh(p["path"])
        assert pin.extents.tolist() == pytest.approx([4, 4, 7])


@REAL_BLENDER
def test_separate_colored_3mf_solids_can_receive_join_interfaces(request_spec, tmp_path):
    lower = trimesh.creation.box(extents=[40, 30, 12])
    lower.apply_translation([0, 0, -6])
    upper = lower.copy()
    upper.apply_translation([0, 0, 12])
    for name, mesh in (("lower", lower), ("upper", upper)):
        mesh.export(tmp_path / (name + ".stl"))
    source = tmp_path / "assembly.3mf"
    write_assembly([dict(id=name, path=str(tmp_path / (name + ".stl")), color=color)
                    for name, color in (("lower", "#123456"), ("upper", "#ABCDEF"))], source)
    raw = dict(sources=[dict(id="color", path=str(source))], connector=request_spec["connector"],
               joints=[dict(negative="color_001", positive="color_002", origin_mm=[0, 0, 0], normal=[0, 0, 1])])
    review = prepare(raw, tmp_path / "colors", blender_executable=BLENDER)
    assert [p["color"] for p in review["parts"]] == ["#123456", "#ABCDEF"]
    assert review["assembly_connectivity_gate"] == "PASS"


@REAL_BLENDER
def test_oblique_cut_preserves_volume_and_builds_actual_features(request_spec, tmp_path):
    request_spec["cuts"][0]["normal"] = [1, 1, 1]
    review = prepare(request_spec, tmp_path / "oblique", blender_executable=BLENDER)
    assert review["collision_gate"] == "PASS"
    assert all(p["volume_round_trip_gate"] == "PASS" for p in review["parts"])
    assert all(f["feature_gate"] == "PASS" for f in review["joints"][0]["features"])


@REAL_BLENDER
@pytest.mark.skipif(not BAMBU.is_file() or not PROFILE_ROOT.is_dir(), reason="Local Bambu profiles unavailable")
def test_real_bambu_search_keeps_support_free_block_intact(request_spec, tmp_path):
    profiles = {kind: resolve_profile(PROFILE_ROOT, kind, name) for kind, name in
                (("machine", "Bambu Lab P1S 0.4 nozzle"), ("process", "0.20mm Standard @BBL X1C"),
                 ("filament", "Bambu PLA Basic @BBL P1S 0.4 nozzle"))}
    profiles["process"]["enable_support"] = "1"
    request_spec["cuts"] = []
    result = search(request_spec, tmp_path / "real-search", profiles=profiles, max_candidates=1, blender_executable=BLENDER)
    assert result["decision"] == "KEEP_INTACT"
    comparison = result["candidates"][0]["slicer_comparison"]
    assert comparison["status"] == "PASS"
    assert comparison["recommend_split"] is False
    assert comparison["candidate_totals"]["filament_g"] > 0
    review = json.loads(Path(result["selected_review_path"]).read_text())
    assert len(review["slice_records"]["baselines"]) == 6
    assert all(r["model_count_gate"] == "PASS" and r["settings_gate"] == "PASS" for r in review["slice_records"]["baselines"])


def test_failed_slicer_does_not_simulate_success(tmp_path):
    stl = tmp_path / "mesh.stl"
    trimesh.creation.box().export(stl)
    executable = tmp_path / "failing-slicer"
    executable.write_text("#!/bin/sh\nexit 1\n")
    executable.chmod(0o755)
    record = slice_stl(stl, tmp_path / "slice", dict(machine={}, process={}, filament={}), executable)
    assert record["status"] == "BLOCKED"
    assert record["time_s"] is None
    assert record["filament_g"] is None
