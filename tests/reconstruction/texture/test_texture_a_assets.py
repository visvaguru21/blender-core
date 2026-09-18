"""
Category A - Asset & extraction tests.

Covers: missing image, unsupported procedural node, atlas-vs-tile detection,
channel interpretation, and source reconstruction on a calibration surface.
"""
import os
import sys
import unittest

import numpy as np

src_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "..", "src"))
if src_dir not in sys.path:
    sys.path.insert(0, src_dir)

from blender_core.reconstruction.texture.reference_inspector import (
    inspect_reference,
    UnresolvedDependencyError,
    COLOR_DATA,
    NON_COLOR_SCALAR,
    NON_COLOR_VECTOR,
)
from blender_core.reconstruction.texture.pattern_extractor import (
    detect_atlas_vs_tile,
    extract_pattern,
    run_calibration_selftest,
    ExtractedPattern,
)
from blender_core.reconstruction.texture.pattern_spec import PatternSpec, PhysicalScale


def _image_reference(available=True, extra_nodes=None):
    return {
        "representation": "image",
        "material_assignments": ["Mat"],
        "images": [
            {"name": "albedo", "path": "/tmp/does_not_exist.png",
             "available": available, "role": "base_color", "colorspace": "sRGB"},
            {"name": "normal", "available": True, "role": "normal"},
            {"name": "rough", "available": True, "role": "roughness"},
        ],
        "uv_layers": ["UVMap"],
        "coordinate_sources": [{"node_name": "TC", "source": "uv"}],
        "shader_nodes": [{"name": "img", "type": "TexImage"},
                         {"name": "bsdf", "type": "BsdfPrincipled"}]
                        + (extra_nodes or []),
    }


class AssetInspectionTests(unittest.TestCase):
    def test_missing_image_is_unresolved(self):
        insp = inspect_reference(_image_reference(available=False))
        self.assertFalse(insp.is_transferable())
        self.assertTrue(any("missing" in d for d in insp.unresolved_dependencies))
        with self.assertRaises(UnresolvedDependencyError):
            insp.assert_transferable()

    def test_available_image_is_transferable(self):
        insp = inspect_reference(_image_reference(available=True))
        self.assertTrue(insp.is_transferable())

    def test_unsupported_procedural_node_reported(self):
        ref = _image_reference(available=True,
                               extra_nodes=[{"name": "osl", "type": "ScriptNodeOSL"}])
        insp = inspect_reference(ref)
        self.assertFalse(insp.is_transferable())
        self.assertTrue(any("unsupported type" in d for d in insp.unresolved_dependencies))

    def test_channel_interpretation_preserved(self):
        insp = inspect_reference(_image_reference(available=True))
        by_role = {i.role: i.channel_interpretation for i in insp.images}
        self.assertEqual(by_role["base_color"], COLOR_DATA)
        self.assertEqual(by_role["normal"], NON_COLOR_VECTOR)
        self.assertEqual(by_role["roughness"], NON_COLOR_SCALAR)

    def test_uv_source_without_uv_layer_is_unresolved(self):
        ref = _image_reference(available=True)
        ref["uv_layers"] = []
        insp = inspect_reference(ref)
        self.assertFalse(insp.is_transferable())
        self.assertTrue(any("UV" in d for d in insp.unresolved_dependencies))


class ExtractionTests(unittest.TestCase):
    def test_atlas_vs_tile_detection(self):
        # Seamless tile: horizontal gradient that wraps (constant columns) -> low seam.
        tile = np.tile(np.linspace(0, 255, 1)[None, :], (32, 32)).astype(np.uint8)
        self.assertEqual(detect_atlas_vs_tile(tile), "tile")
        # Atlas: strong left/right difference (0 on left, 255 on right) -> no wrap.
        atlas = np.zeros((32, 32), dtype=np.uint8)
        atlas[:, -1] = 255
        atlas[:, 0] = 0
        atlas[:, 16:] = 255
        self.assertEqual(detect_atlas_vs_tile(atlas), "atlas")

    def test_calibration_selftest_reconstructs_source(self):
        insp = inspect_reference(_image_reference(available=True))
        spec = PatternSpec(spec_id="cal", representation="image",
                           physical_scale=PhysicalScale(repeat_pitch_mm=10.0, known=True))
        img = (np.random.default_rng(0).random((48, 48, 3)) * 255).astype(np.uint8)
        extracted = extract_pattern(insp, spec, source_image=img)
        self.assertIsNotNone(extracted.calibration)
        self.assertTrue(extracted.calibration.passed)
        self.assertLessEqual(extracted.calibration.metric,
                             extracted.calibration.tolerance)

    def test_calibration_fails_with_unsupported_components(self):
        bad = ExtractedPattern(representation="procedural", unsupported=["osl"])
        result = run_calibration_selftest(bad)
        self.assertFalse(result.passed)

    def test_extracted_image_records_atlas_and_repeat_scale(self):
        insp = inspect_reference(_image_reference(available=True))
        spec = PatternSpec(spec_id="scale", representation="image",
                           physical_scale=PhysicalScale(repeat_pitch_mm=10.0, known=True))
        # Periodic pattern with a clear 8px repeat.
        row = np.tile(np.concatenate([np.zeros(4), np.ones(4) * 255]), 8)
        img = np.tile(row[None, :], (64, 1)).astype(np.uint8)
        extracted = extract_pattern(insp, spec, source_image=img)
        self.assertIn("atlas_or_tile", extracted.payload)
        self.assertIn("repeat_scale_px", extracted.payload)


if __name__ == "__main__":
    unittest.main()
