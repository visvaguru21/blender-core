"""
Category C - Appearance tests.

Covers: multi-lighting determinism, normal-direction correctness,
scale-invariant quality, boundary coverage, and no exclusion leakage.
"""
import os
import sys
import unittest

src_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "..", "src"))
if src_dir not in sys.path:
    sys.path.insert(0, src_dir)

from blender_core.reconstruction.texture.pattern_spec import (
    PatternSpec, PhysicalScale, MappingConfig, SurfaceScope,
)
from blender_core.reconstruction.texture.reference_inspector import (
    inspect_reference, NON_COLOR_VECTOR,
)
from blender_core.reconstruction.texture.pattern_extractor import extract_pattern
from blender_core.reconstruction.texture.surface_mapping import (
    SurfaceRegion, plan_mapping,
)
from blender_core.reconstruction.texture.pattern_applicator import apply_appearance
from blender_core.reconstruction.texture.pattern_validator import (
    validate_result, MeasuredValues,
)


def _setup(included=None, excluded=None):
    ref = {
        "representation": "image",
        "images": [
            {"name": "albedo", "available": True, "role": "base_color"},
            {"name": "normal", "available": True, "role": "normal"},
        ],
        "uv_layers": ["UVMap"],
        "coordinate_sources": [{"node_name": "TC", "source": "uv"}],
        "shader_nodes": [{"name": "img", "type": "TexImage"},
                         {"name": "bsdf", "type": "BsdfPrincipled"},
                         {"name": "nm", "type": "NormalMap"}],
    }
    spec = PatternSpec(
        spec_id="appear", representation="image",
        physical_scale=PhysicalScale(repeat_pitch_mm=10.0, known=True),
        mapping=MappingConfig(method="planar", seam_policy="none"),
        surface_scope=SurfaceScope(included_regions=included or ["side"],
                                   excluded_regions=excluded or ["rim"]),
    )
    insp = inspect_reference(ref)
    extracted = extract_pattern(insp, spec)
    regions = [SurfaceRegion("side", "planar", (100.0, 40.0)),
               SurfaceRegion("rim", "planar", (100.0, 5.0))]
    mapping = plan_mapping(regions, spec)
    return spec, extracted, mapping


class AppearanceTests(unittest.TestCase):
    def test_determinism_no_random_variation(self):
        spec, extracted, mapping = _setup()
        t1, t2 = {"body_count": 1}, {"body_count": 1}
        a1 = apply_appearance(t1, extracted, mapping, spec)
        a2 = apply_appearance(t2, extracted, mapping, spec)
        # Identical inputs -> identical assignments (no lighting-dependent randomness)
        self.assertEqual(a1.assignments, a2.assignments)
        for region_cfg in a1.assignments.values():
            self.assertFalse(region_cfg["random_variation"])

    def test_normal_direction_channel_preserved(self):
        spec, extracted, mapping = _setup()
        target = {"body_count": 1}
        applied = apply_appearance(target, extracted, mapping, spec)
        side = applied.assignments["side"]
        self.assertTrue(side["normal"]["enabled"])
        self.assertEqual(side["normal"]["space"], "tangent")
        self.assertEqual(side["channel_interpretations"].get("normal"),
                         NON_COLOR_VECTOR)

    def test_scale_invariant_quality(self):
        spec, extracted, mapping = _setup()
        target = {"body_count": 1}
        applied = apply_appearance(target, extracted, mapping, spec)
        diag = {"checker": {}, "directional_grid": {}}
        # Same pattern viewed at two pitches within tolerance both accept.
        for measured_pitch in (10.0, 10.5):
            measured = MeasuredValues(pitch_mm=measured_pitch, coverage_pct=99.5)
            report = validate_result(spec, mapping, applied, measured,
                                     render_diagnostics=diag)
            self.assertTrue(report.numerical_passed, report.failed_metrics())

    def test_boundary_coverage_gate(self):
        spec, extracted, mapping = _setup()
        target = {"body_count": 1}
        applied = apply_appearance(target, extracted, mapping, spec)
        diag = {"checker": {}, "directional_grid": {}}
        good = validate_result(spec, mapping, applied,
                               MeasuredValues(pitch_mm=10.0, coverage_pct=99.0),
                               render_diagnostics=diag)
        self.assertTrue(good.accepted)
        bad = validate_result(spec, mapping, applied,
                              MeasuredValues(pitch_mm=10.0, coverage_pct=90.0),
                              render_diagnostics=diag)
        self.assertIn("coverage", bad.failed_metrics())

    def test_no_exclusion_leakage(self):
        spec, extracted, mapping = _setup()
        target = {"body_count": 1}
        applied = apply_appearance(target, extracted, mapping, spec)
        # Excluded 'rim' must never receive an assignment.
        self.assertIn("side", applied.assignments)
        self.assertNotIn("rim", applied.assignments)
        diag = {"checker": {}, "directional_grid": {}}
        leaky = validate_result(spec, mapping, applied,
                                MeasuredValues(pitch_mm=10.0, coverage_pct=99.0,
                                               exclusion_leakage_pct=2.0),
                                render_diagnostics=diag)
        self.assertIn("exclusion_leakage", leaky.failed_metrics())

    def test_render_diagnostics_required_for_acceptance(self):
        spec, extracted, mapping = _setup()
        target = {"body_count": 1}
        applied = apply_appearance(target, extracted, mapping, spec)
        # Numerically fine but no diagnostics -> not accepted.
        report = validate_result(spec, mapping, applied,
                                 MeasuredValues(pitch_mm=10.0, coverage_pct=99.0),
                                 render_diagnostics={})
        self.assertTrue(report.numerical_passed)
        self.assertFalse(report.accepted)
        self.assertTrue(report.missing_diagnostics)


if __name__ == "__main__":
    unittest.main()
