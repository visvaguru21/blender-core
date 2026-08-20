"""Unit tests for intent classification and evidence ledger."""

import trimesh
from tools.print_opt.analysis.classify import classify_intent


def test_classify_functional():
    box = trimesh.creation.box(extents=(60, 40, 20))
    res = classify_intent(box, filename_hint="motor_mount_bracket.stl")
    assert res["class"] == "functional"
    assert res["confidence"] >= 0.70
    assert res["profile_suggested"] == "functional-structural"
    assert len(res["evidence"]) > 0


def test_classify_decorative():
    sphere = trimesh.creation.icosphere(subdivisions=3, radius=25)
    res = classify_intent(sphere, filename_hint="dragon_figurine.stl")
    assert res["class"] == "decorative"
    assert res["confidence"] >= 0.70
    assert res["profile_suggested"] == "decorative-display"
    assert len(res["evidence"]) > 0


def test_classify_ambiguous_requires_confirmation():
    box = trimesh.creation.box(extents=(30, 30, 30))
    res = classify_intent(box, filename_hint="object_123.stl", confidence_threshold=0.85)
    assert "requires_confirmation" in res
    assert "evidence" in res
