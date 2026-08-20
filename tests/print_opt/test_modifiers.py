"""Unit tests for modifier geometry generation."""

import trimesh
from tools.print_opt.modifiers.shapes import generate_modifier_mesh


def test_generate_cylinder_modifier():
    spec = {
        "shape": "cylinder",
        "bounds": {"radius": 5.0, "height": 20.0},
        "center": [10.0, 20.0, 5.0]
    }
    mesh = generate_modifier_mesh(spec)
    assert mesh.is_watertight
    assert mesh.volume > 0
    assert abs(mesh.centroid[0] - 10.0) < 0.1
    assert abs(mesh.centroid[1] - 20.0) < 0.1


def test_generate_box_modifier():
    spec = {
        "shape": "box",
        "bounds": {"extents": [30.0, 20.0, 10.0]},
        "center": [0.0, 0.0, 5.0]
    }
    mesh = generate_modifier_mesh(spec)
    assert mesh.is_watertight
    assert mesh.volume > 0
