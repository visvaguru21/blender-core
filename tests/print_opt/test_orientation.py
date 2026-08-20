"""Unit tests for orientation optimization."""

import trimesh
from tools.print_opt.orientation.optimize import score_orientations


def test_orientation_scoring():
    tall_plate = trimesh.creation.box(extents=(10, 100, 100))
    res = score_orientations(tall_plate, intent_profile="functional-structural")
    
    assert "best_orientation" in res
    assert len(res["ranked_candidates"]) > 0
    assert "composite_score" in res["best_orientation"]
    assert "strength_score" in res["best_orientation"]
