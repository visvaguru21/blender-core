"""Deferred combined-run checks for experimental workflow geometry and bounds."""

import numpy as np

from blender_core.lithophane.adaptive import sample_conforming_grid
from blender_core.lithophane.color_engine import decompose_cmykw_layers
from blender_core.lithophane.mesh_engine import generate_circular_flat_mesh
from blender_core.lithophane.qa import audit_mesh
from blender_core.lithophane.spec import LithophaneSpec, MountType, ShapeType
from blender_core.lithophane.stand import lightbox_plan, make_panel_stand


def test_circular_panel_has_one_closed_solid_and_expected_diameter():
    spec = LithophaneSpec(shape=ShapeType.CIRCULAR_FLAT, width_mm=20, height_mm=20,
                          pitch_mm=1, mount_type=MountType.NONE, border_width_mm=0)
    field = np.full((21, 21), 1.5, dtype=np.float32)
    vertices, faces = generate_circular_flat_mesh(field, spec)
    qa = audit_mesh(vertices, faces, expected_width_mm=20, expected_height_mm=20)
    assert qa["status"] == "PASS"
    assert qa["component_count"] == 1


def test_adaptive_grid_preserves_a_linear_thickness_field():
    y, x = np.meshgrid(np.linspace(0, 1, 51), np.linspace(0, 1, 41), indexing="ij")
    field = (0.8 + x + y).astype(np.float32)
    sampled, rows, cols, report = sample_conforming_grid(field, 0.01)
    assert sampled.shape == (2, 2)
    assert rows.tolist() == [0, 50]
    assert cols.tolist() == [0, 40]
    assert report["maximum_reconstructed_thickness_error_mm"] <= 0.01


def test_stand_is_a_closed_candidate_with_recorded_slot_clearance():
    vertices, faces, report = make_panel_stand(90, 3, total_clearance_mm=0.5)
    qa = audit_mesh(vertices, faces, expected_width_mm=report["stand_length_mm"],
                    expected_height_mm=report["stand_height_mm"])
    assert qa["status"] == "PASS"
    assert report["slot_width_mm"] == 3.5


def test_adaptive_grid_checks_triangular_saddle_error():
    y, x = np.meshgrid(np.linspace(0, 1, 5), np.linspace(0, 1, 5), indexing="ij")
    field = (0.8 + x * y).astype(np.float32)
    sampled, rows, cols, report = sample_conforming_grid(field, 0.01)
    # Four bilinear corners are exact, but their exported triangles are not.
    assert sampled.shape != (2, 2)
    assert report["maximum_reconstructed_thickness_error_mm"] <= 0.01


def test_adaptive_arc_preserves_curvature_samples():
    field = np.full((11, 21), 1.5, dtype=np.float32)
    sampled, rows, cols, report = sample_conforming_grid(field, 0.01, preserve_columns=True)
    assert sampled.shape == (2, 21)
    assert cols.tolist() == list(range(21))
    assert report["columns_preserved"] is True


def test_lightbox_plan_requires_a_described_low_voltage_setup():
    plan = lightbox_plan(led_to_panel_mm=30, diffuser="opal sheet", low_voltage_supply="listed 12 V adapter")
    assert plan["status"] == "unverified_lightbox_plan"
    assert any("temperature" in check for check in plan["checks"])


def test_color_study_has_five_distinct_candidate_fields():
    rgb = np.zeros((4, 4, 3), dtype=np.float32)
    rgb[:, 2:] = (1, 0, 0)
    channels = decompose_cmykw_layers(rgb, LithophaneSpec())
    assert set(channels) == {"white", "cyan", "magenta", "yellow", "black"}
    assert np.all(channels["black"][:, :2] > 0)
    assert np.all(channels["black"][:, 2:] == 0)
