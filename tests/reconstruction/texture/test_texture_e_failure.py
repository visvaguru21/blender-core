"""
Category E - Failure & regression tests (orchestrator level).

Covers: missing texture mid-run, invalid UVs, stale cache, rollback on failure,
unsatisfiable constraints, and full enumeration of retained outcome states.
"""
import os
import sys
import copy
import unittest

src_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "..", "src"))
if src_dir not in sys.path:
    sys.path.insert(0, src_dir)

from blender_core.reconstruction.texture.pattern_spec import (
    PatternSpec, PhysicalScale, MappingConfig, ReliefConfig, SurfaceScope, QualityLimits,
)
from blender_core.reconstruction.texture.surface_mapping import SurfaceRegion
from blender_core.reconstruction.texture import pattern_orchestrator as po
from blender_core.reconstruction.texture.pattern_orchestrator import (
    PatternTransferOrchestrator,
)


def _image_ref(available=True, uv=True, unsupported=False):
    nodes = [{"name": "img", "type": "TexImage"},
             {"name": "bsdf", "type": "BsdfPrincipled"}]
    if unsupported:
        nodes.append({"name": "osl", "type": "ScriptNodeOSL"})
    return {
        "representation": "image",
        "images": [{"name": "albedo", "available": available, "role": "base_color"}],
        "uv_layers": ["UVMap"] if uv else [],
        "coordinate_sources": [{"node_name": "TC", "source": "uv"}],
        "shader_nodes": nodes,
    }


def _image_spec(distortion_limit=10.0):
    return PatternSpec(
        spec_id="e", representation="image",
        physical_scale=PhysicalScale(repeat_pitch_mm=10.0, known=True),
        mapping=MappingConfig(method="planar", seam_policy="none"),
        surface_scope=SurfaceScope(included_regions=["side"]),
        quality=QualityLimits(mapping_distortion_pct=distortion_limit),
    )


def _regions():
    return [SurfaceRegion("side", "planar", (100.0, 40.0))]


def _target():
    return {"body_count": 1, "wall_thickness_mm": 3.0,
            "regions": [{"region_id": "side"}]}


class FailureRegressionTests(unittest.TestCase):
    def test_missing_texture_yields_missing_source_assets(self):
        orch = PatternTransferOrchestrator()
        res = orch.run(_image_ref(available=False), _image_spec(), _target(),
                       _regions())
        self.assertEqual(res.status, po.MISSING_SOURCE_ASSETS)

    def test_unsupported_node_yields_unsupported_representation(self):
        orch = PatternTransferOrchestrator()
        res = orch.run(_image_ref(unsupported=True), _image_spec(), _target(),
                       _regions())
        self.assertEqual(res.status, po.UNSUPPORTED_REPRESENTATION)

    def test_invalid_uv_yields_missing_source_assets(self):
        orch = PatternTransferOrchestrator()
        res = orch.run(_image_ref(uv=False), _image_spec(), _target(), _regions())
        self.assertEqual(res.status, po.MISSING_SOURCE_ASSETS)

    def test_unknown_physical_scale(self):
        spec = _image_spec()
        spec.physical_scale = PhysicalScale(known=False)
        orch = PatternTransferOrchestrator()
        res = orch.run(_image_ref(), spec, _target(), _regions())
        self.assertEqual(res.status, po.UNKNOWN_PHYSICAL_SCALE)

    def test_mapping_constraints_incompatible_projection(self):
        orch = PatternTransferOrchestrator()
        regions = [SurfaceRegion("side", "organic", (100.0, 40.0),
                                 projection_ambiguous=True)]
        res = orch.run(_image_ref(), _image_spec(), _target(), regions)
        self.assertEqual(res.status, po.MAPPING_CONSTRAINTS_INCOMPATIBLE)

    def test_unsatisfiable_distortion_constraint(self):
        # Force a tiny distortion budget the tapered wall cannot meet.
        spec = _image_spec(distortion_limit=0.001)
        spec.mapping = MappingConfig(method="metric_uv", seam_policy="hidden",
                                     seam_location="back")
        orch = PatternTransferOrchestrator()
        regions = [SurfaceRegion("side", "tapered", (100.0, 60.0), taper_ratio=2.0)]
        res = orch.run(_image_ref(), spec, _target(), regions)
        self.assertEqual(res.status, po.MAPPING_CONSTRAINTS_INCOMPATIBLE)

    def test_geometry_failure_rolls_back(self):
        spec = PatternSpec(
            spec_id="geo", representation="relief",
            physical_scale=PhysicalScale(repeat_pitch_mm=8.0, known=True),
            mapping=MappingConfig(method="surface_distance", seam_policy="none"),
            relief=ReliefConfig(enabled=True, depth_mm=1.0, motif_family="groove",
                                affects_cad=True, min_wall_thickness_mm=1.0),
            surface_scope=SurfaceScope(included_regions=["side"]),
        )
        ref = {"representation": "relief",
               "repeated_features": [
                   {"name": "grooves", "motif_family": "groove", "count": 8},
                   {"name": "carrier", "motif_family": "unknown", "count": 1,
                    "is_carrier": True}]}
        target = {"body_count": 2, "wall_thickness_mm": 3.0,  # split -> fails check
                  "regions": [{"region_id": "side"}]}
        original = copy.deepcopy(target)
        orch = PatternTransferOrchestrator()
        res = orch.run(ref, spec, target, [SurfaceRegion("side", "geometric_motif",
                                                          (120.0, 60.0))])
        self.assertEqual(res.status, po.GEOMETRY_VALIDATION_FAILED)
        self.assertTrue(res.rolled_back)
        # Target restored to its pre-run state (no relief_regions added).
        self.assertEqual(target, original)

    def test_not_converged_when_metrics_fail(self):
        orch = PatternTransferOrchestrator()
        from blender_core.reconstruction.texture.pattern_validator import MeasuredValues
        # Coverage below limit and no fitter supplied -> not converged + rollback.
        measured = MeasuredValues(pitch_mm=10.0, coverage_pct=50.0)
        res = orch.run(_image_ref(), _image_spec(), _target(), _regions(),
                       measured=measured)
        self.assertEqual(res.status, po.NOT_CONVERGED)
        self.assertTrue(res.rolled_back)

    def test_cache_hit_and_stale_cache_invalidation(self):
        orch = PatternTransferOrchestrator()
        r1 = orch.run(_image_ref(), _image_spec(), _target(), _regions())
        self.assertFalse(r1.from_cache)
        r2 = orch.run(_image_ref(), _image_spec(), _target(), _regions())
        self.assertTrue(r2.from_cache)          # identical inputs -> cached
        # Change a relevant input (pitch) -> cache must NOT be reused (stale).
        spec2 = _image_spec()
        spec2.physical_scale.repeat_pitch_mm = 20.0
        r3 = orch.run(_image_ref(), spec2, _target(), _regions())
        self.assertFalse(r3.from_cache)

    def test_all_outcome_states_reachable_and_distinct(self):
        self.assertEqual(len(set(po.OUTCOME_STATES)), 7)
        for s in (po.ACCEPTED, po.MISSING_SOURCE_ASSETS,
                  po.UNSUPPORTED_REPRESENTATION, po.UNKNOWN_PHYSICAL_SCALE,
                  po.MAPPING_CONSTRAINTS_INCOMPATIBLE,
                  po.GEOMETRY_VALIDATION_FAILED, po.NOT_CONVERGED):
            self.assertIn(s, po.OUTCOME_STATES)


if __name__ == "__main__":
    unittest.main()
