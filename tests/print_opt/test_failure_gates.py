"""Unit and Negative tests for the 12 silent failure validation gates."""

import trimesh
from tools.print_opt.modifiers.validate import validate_plan_and_modifiers


def test_gate_8_non_watertight_mesh():
    base_mesh = trimesh.creation.box(extents=(50, 50, 20))
    open_mesh = trimesh.creation.box(extents=(10, 10, 10))
    open_mesh.faces = open_mesh.faces[:-2]  # remove faces to make it non-watertight

    modifiers = [{
        "id": "bad_mesh_mod",
        "mesh": open_mesh,
        "params": {"wall_loops": 5}
    }]

    report = validate_plan_and_modifiers(base_mesh, modifiers)
    assert report["status"] == "FAIL"
    gate_8 = next(g for g in report["gates"] if "gate_8" in g["gate_id"])
    assert gate_8["status"] == "FAIL"


def test_gate_2_sub_line_width_modifier():
    base_mesh = trimesh.creation.box(extents=(50, 50, 20))
    tiny_box = trimesh.creation.box(extents=(0.2, 0.2, 0.2))

    modifiers = [{
        "id": "tiny_mod",
        "mesh": tiny_box,
        "params": {"wall_loops": 5}
    }]

    report = validate_plan_and_modifiers(base_mesh, modifiers, line_width_mm=0.42)
    assert report["status"] == "FAIL"
    gate_2 = next(g for g in report["gates"] if "gate_2" in g["gate_id"])
    assert gate_2["status"] == "FAIL"


def test_gate_4_illegal_parameter_key():
    base_mesh = trimesh.creation.box(extents=(50, 50, 20))
    mod_box = trimesh.creation.box(extents=(10, 10, 10))

    modifiers = [{
        "id": "illegal_key_mod",
        "mesh": mod_box,
        "params": {"layer_height": 0.28, "brim_type": "outer_only"}
    }]

    report = validate_plan_and_modifiers(base_mesh, modifiers)
    assert report["status"] == "FAIL"
    gate_4 = [g for g in report["gates"] if "gate_4" in g["gate_id"]]
    assert len(gate_4) >= 1
    assert all(g["status"] == "FAIL" for g in gate_4)


def test_gate_10_centroid_outside_parent():
    base_mesh = trimesh.creation.box(extents=(50, 50, 20))
    floating_box = trimesh.creation.box(extents=(10, 10, 10)).apply_translation([500, 500, 500])

    modifiers = [{
        "id": "floating_mod",
        "mesh": floating_box,
        "params": {"wall_loops": 5}
    }]

    report = validate_plan_and_modifiers(base_mesh, modifiers)
    assert report["status"] == "FAIL"
    gate_10 = next(g for g in report["gates"] if "gate_10" in g["gate_id"])
    assert gate_10["status"] == "FAIL"
