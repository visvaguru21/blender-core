"""Unit tests for geometric analysis tools."""

import numpy as np
import trimesh

from tools.print_opt.analysis.thickness import compute_thickness_field
from tools.print_opt.analysis.features import detect_features
from tools.print_opt.analysis.sections import compute_cross_sections
from tools.print_opt.analysis.overhangs import analyze_overhangs


def test_thickness_box():
    # Box of 50x50x10 mm -> thickness should be ~10mm
    box = trimesh.creation.box(extents=(50, 50, 10))
    res = compute_thickness_field(box, num_samples=100)
    assert res["min_thickness_mm"] > 0.0
    assert res["median_thickness_mm"] <= 55.0
    assert "p10_thickness_mm" in res


def test_features_detection():
    # Box with a through-hole
    box = trimesh.creation.box(extents=(60, 40, 20))
    cyl = trimesh.creation.cylinder(radius=2.25, height=30)  # M4 clearance hole Ø4.5mm
    mesh = box.difference(cyl)
    
    res = detect_features(mesh)
    assert "fastener_holes" in res
    assert "planar_faces" in res
    assert len(res["planar_faces"]) >= 2


def test_cross_sections_neck():
    # Dumbbell / neck shape: two large boxes joined by thin bridge
    b1 = trimesh.creation.box(extents=(30, 30, 20)).apply_translation([-25, 0, 0])
    b2 = trimesh.creation.box(extents=(30, 30, 20)).apply_translation([25, 0, 0])
    neck = trimesh.creation.box(extents=(25, 8, 8)).apply_translation([0, 0, 0])
    mesh = trimesh.util.concatenate([b1, b2, neck])

    res = compute_cross_sections(mesh, num_slices=20, axis="x")
    assert res["min_area_mm2"] > 0
    assert res["max_area_mm2"] > res["min_area_mm2"]
    assert len(res["bottlenecks"]) >= 1


def test_overhang_analysis():
    # T-shaped overhang
    stem = trimesh.creation.box(extents=(10, 10, 30)).apply_translation([0, 0, 15])
    bar = trimesh.creation.box(extents=(40, 10, 10)).apply_translation([0, 0, 35])
    mesh = trimesh.util.concatenate([stem, bar])

    res = analyze_overhangs(mesh)
    assert res["overhang_area_mm2"] > 0
    assert res["support_needed"] is True
