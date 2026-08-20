"""Unit tests for 9-zone segmentation engine."""

import trimesh
from tools.print_opt.zoning.segment import segment_zones


def test_segment_zones_bracket():
    box = trimesh.creation.box(extents=(80, 50, 20))
    res = segment_zones(box)
    
    assert res["zone_count"] > 0
    assert "zones" in res
    assert res["has_bulk_interior"] is True
    for z in res["zones"]:
        assert "id" in z
        assert "type" in z
        assert "criticality" in z
        assert "bounds" in z
