"""
Category B - Mapping tests.

Covers: planar physical scale, nonuniform transform, size change, tapered-wall
distortion, seam placement, orientation tolerance, and projection-ambiguity
rejection.
"""
import os
import sys
import unittest

src_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "..", "src"))
if src_dir not in sys.path:
    sys.path.insert(0, src_dir)

from blender_core.reconstruction.texture.pattern_spec import (
    PatternSpec, PhysicalScale, Orientation, MappingConfig,
)
from blender_core.reconstruction.texture.surface_mapping import (
    SurfaceRegion, plan_mapping, measure_distortion_pct,
)


def _spec(method="planar", seam="none", seam_loc=None, region_methods=None,
          direction=0.0):
    return PatternSpec(
        spec_id="map",
        representation="image",
        physical_scale=PhysicalScale(repeat_pitch_mm=10.0, known=True),
        orientation=Orientation(preferred_direction_deg=direction),
        mapping=MappingConfig(method=method, seam_policy=seam,
                              seam_location=seam_loc,
                              region_methods=region_methods or {}),
    )


class MappingTests(unittest.TestCase):
    def test_planar_physical_scale_zero_distortion(self):
        regions = [SurfaceRegion("panel", "planar", (120.0, 80.0))]
        plan = plan_mapping(regions, _spec("planar"))
        self.assertEqual(len(plan.regions), 1)
        self.assertAlmostEqual(plan.regions[0].distortion_pct, 0.0, places=3)
        self.assertEqual(plan.regions[0].method, "planar")

    def test_distortion_metric_definition(self):
        self.assertAlmostEqual(measure_distortion_pct(100.0, 110.0), 10.0, places=3)
        self.assertEqual(measure_distortion_pct(0.0, 5.0), 0.0)

    def test_nonuniform_transform_via_region_override(self):
        # Override a single region onto cylindrical unwrap.
        spec = _spec("planar", region_methods={"wall": "cylindrical"},
                     seam_loc="back_center")
        regions = [SurfaceRegion("wall", "cylindrical", (200.0, 60.0))]
        plan = plan_mapping(regions, spec)
        self.assertEqual(plan.regions[0].method, "cylindrical")
        self.assertEqual(plan.regions[0].seam_location, "back_center")

    def test_size_change_reflected_in_checker_pitch(self):
        spec = _spec("planar")
        spec.physical_scale.repeat_pitch_mm = 25.0
        regions = [SurfaceRegion("panel", "planar", (100.0, 100.0))]
        plan = plan_mapping(regions, spec)
        self.assertEqual(plan.diagnostics["checker"]["pitch_mm"], 25.0)

    def test_tapered_wall_distortion_measured_and_bounded(self):
        spec = _spec("metric_uv", seam="hidden", seam_loc="back_center")
        regions = [SurfaceRegion("wall", "tapered", (100.0, 60.0), taper_ratio=1.5)]
        plan = plan_mapping(regions, spec)
        r = plan.regions[0]
        self.assertEqual(r.method, "metric_uv")
        self.assertGreater(r.distortion_pct, 0.0)      # taper induces residual
        self.assertLessEqual(r.distortion_pct, spec.quality.mapping_distortion_pct)

    def test_seam_placement_explicit_for_cylindrical(self):
        spec = _spec("cylindrical", seam="hidden", seam_loc="rear_seam")
        regions = [SurfaceRegion("body", "cylindrical", (300.0, 90.0))]
        plan = plan_mapping(regions, spec)
        self.assertEqual(plan.regions[0].seam_location, "rear_seam")

    def test_orientation_tolerance_directional_grid(self):
        spec = _spec("planar", direction=30.0)
        regions = [SurfaceRegion("panel", "planar", (100.0, 100.0))]
        plan = plan_mapping(regions, spec)
        grid = plan.diagnostics["directional_grid"]
        self.assertEqual(grid["preferred_direction_deg"], 30.0)
        # planar keeps the global frame -> no direction error
        self.assertLessEqual(grid["max_direction_error_deg"],
                             spec.quality.direction_error_deg)

    def test_projection_ambiguity_rejected(self):
        spec = _spec("object_space")
        regions = [SurfaceRegion("bulge", "organic", (100.0, 100.0),
                                 projection_ambiguous=True)]
        plan = plan_mapping(regions, spec)
        self.assertEqual(len(plan.regions), 0)
        self.assertTrue(any("ambiguous" in r for r in plan.rejected))

    def test_geometric_motif_uses_surface_distance(self):
        spec = _spec("surface_distance")
        regions = [SurfaceRegion("ribs", "geometric_motif", (150.0, 40.0))]
        plan = plan_mapping(regions, spec)
        self.assertEqual(plan.regions[0].method, "surface_distance")
        self.assertTrue(plan.regions[0].directions_local)


if __name__ == "__main__":
    unittest.main()
