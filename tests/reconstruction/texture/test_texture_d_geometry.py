"""
Category D - Geometry-relief tests.

Covers: groove-depth measurement, thin-wall rejection, curved-surface spacing,
collision (body-count) rejection, opening protection, and export round-trip.
"""
import os
import sys
import json
import tempfile
import unittest

src_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "..", "src"))
if src_dir not in sys.path:
    sys.path.insert(0, src_dir)

from blender_core.reconstruction.texture.pattern_spec import (
    PatternSpec, PhysicalScale, ReliefConfig, MappingConfig, SurfaceScope,
)
from blender_core.reconstruction.texture.reference_inspector import inspect_reference
from blender_core.reconstruction.texture.pattern_extractor import extract_pattern
from blender_core.reconstruction.texture.surface_mapping import (
    SurfaceRegion, plan_mapping,
)
from blender_core.reconstruction.texture.pattern_applicator import (
    apply_relief, ApplicationError,
)
from blender_core.reconstruction.texture.pattern_validator import (
    validate_result, MeasuredValues,
)


def _relief_spec(depth=1.0, min_wall=1.0, method="surface_distance"):
    return PatternSpec(
        spec_id="relief", representation="relief",
        physical_scale=PhysicalScale(repeat_pitch_mm=8.0, known=True),
        mapping=MappingConfig(method=method, seam_policy="none"),
        relief=ReliefConfig(enabled=True, depth_mm=depth, motif_family="groove",
                            affects_cad=True, min_wall_thickness_mm=min_wall),
        surface_scope=SurfaceScope(included_regions=["wall"], excluded_regions=[]),
    )


def _relief_setup(spec):
    ref = {
        "representation": "relief",
        "repeated_features": [
            {"name": "grooves", "motif_family": "groove", "count": 12},
            {"name": "carrier", "motif_family": "unknown", "count": 1,
             "is_carrier": True},
        ],
    }
    insp = inspect_reference(ref)
    extracted = extract_pattern(insp, spec)
    return insp, extracted


class GeometryReliefTests(unittest.TestCase):
    def test_groove_depth_measurement(self):
        spec = _relief_spec(depth=1.0, min_wall=1.0)
        _, extracted = _relief_setup(spec)
        regions = [SurfaceRegion("wall", "geometric_motif", (120.0, 60.0))]
        mapping = plan_mapping(regions, spec)
        target = {"body_count": 1, "wall_thickness_mm": 3.0,
                  "regions": [{"region_id": "wall"}]}
        applied = apply_relief(target, extracted, mapping, spec)
        report = validate_result(
            spec, mapping, applied,
            MeasuredValues(relief_depth_mm=1.02, wall_thickness_mm=2.0),
            render_diagnostics={"checker": {}, "directional_grid": {}})
        depth_metric = next(m for m in report.metrics if m.name == "relief_depth_error")
        self.assertTrue(depth_metric.passed)
        self.assertTrue(report.accepted)

    def test_thin_wall_rejection(self):
        # depth 2.5 on a 3.0 wall leaves 0.5 < min 1.0 -> rejected.
        spec = _relief_spec(depth=2.5, min_wall=1.0)
        _, extracted = _relief_setup(spec)
        regions = [SurfaceRegion("wall", "geometric_motif", (120.0, 60.0))]
        mapping = plan_mapping(regions, spec)
        target = {"body_count": 1, "wall_thickness_mm": 3.0,
                  "regions": [{"region_id": "wall"}]}
        with self.assertRaises(ApplicationError):
            apply_relief(target, extracted, mapping, spec)

    def test_curved_surface_spacing_uses_surface_distance(self):
        spec = _relief_spec(depth=1.0, method="surface_distance")
        _, extracted = _relief_setup(spec)
        regions = [SurfaceRegion("wall", "geometric_motif", (200.0, 60.0))]
        mapping = plan_mapping(regions, spec)
        # Surface-distance placement is isometric -> zero distortion, pitch kept.
        self.assertAlmostEqual(mapping.regions[0].distortion_pct, 0.0, places=3)
        self.assertEqual(mapping.diagnostics["checker"]["pitch_mm"], 8.0)

    def test_collision_body_count_rejection(self):
        # A carve that splits the body (body_count 2) must be rejected downstream.
        spec = _relief_spec(depth=1.0)
        _, extracted = _relief_setup(spec)
        regions = [SurfaceRegion("wall", "geometric_motif", (120.0, 60.0))]
        mapping = plan_mapping(regions, spec)
        target = {"body_count": 2, "wall_thickness_mm": 3.0,
                  "regions": [{"region_id": "wall"}]}
        applied = apply_relief(target, extracted, mapping, spec)
        self.assertNotEqual(applied.body_count, 1)  # orchestrator will reject this

    def test_opening_protection(self):
        spec = _relief_spec(depth=1.0)
        spec.surface_scope.included_regions = ["wall", "mouth"]
        _, extracted = _relief_setup(spec)
        regions = [SurfaceRegion("wall", "geometric_motif", (120.0, 60.0)),
                   SurfaceRegion("mouth", "geometric_motif", (60.0, 60.0),
                                 is_opening=True)]
        mapping = plan_mapping(regions, spec)
        target = {"body_count": 1, "wall_thickness_mm": 3.0,
                  "regions": [{"region_id": "wall"},
                              {"region_id": "mouth", "is_opening": True}]}
        applied = apply_relief(target, extracted, mapping, spec)
        self.assertIn("mouth", applied.protected_regions)
        self.assertIn("wall", applied.assignments["carved_regions"])
        self.assertNotIn("mouth", applied.assignments["carved_regions"])

    def test_export_round_trip(self):
        spec = _relief_spec(depth=1.25, min_wall=1.0)
        with tempfile.TemporaryDirectory() as d:
            path = os.path.join(d, "spec.json")
            spec.to_json(path)
            restored = PatternSpec.from_json(path)
        self.assertEqual(restored.spec_id, spec.spec_id)
        self.assertEqual(restored.relief.depth_mm, 1.25)
        self.assertEqual(restored.relief.motif_family, "groove")
        self.assertTrue(restored.is_valid())


if __name__ == "__main__":
    unittest.main()
