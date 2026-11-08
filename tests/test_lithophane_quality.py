"""Quality gates for strict specs, presets, REST jobs, and exported geometry."""

import io
from pathlib import Path
import tempfile
import unittest

import numpy as np
from PIL import Image

from blender_core.lithophane import LithophaneSpec, audit_mesh, get_filament_profile, get_preset_catalog, process_image_to_thickness
from blender_core.runtime.web_api import generate_lithophane_job


class TestLithophaneQuality(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        encoded = io.BytesIO()
        Image.new("RGB", (32, 48), (120, 90, 60)).save(encoded, format="PNG")
        self.image = encoded.getvalue()
        self.spec = {
            "spec_version": 2,
            "shape": "flat",
            "width_mm": 20.0,
            "height_mm": 30.0,
            "pitch_mm": 0.5,
            "mount_type": "none",
            "border_width_mm": 0.0,
            "min_thickness_mm": 0.8,
            "max_thickness_mm": 2.4,
        }

    def tearDown(self):
        self.tmp.cleanup()

    def test_strict_spec_rejects_unknown_nonfinite_and_excessive_grid(self):
        with self.assertRaisesRegex(ValueError, "Unknown lithophane setting"):
            LithophaneSpec.from_dict({"pixel_size_mm": 0.2})
        with self.assertRaisesRegex(ValueError, "width_mm must be finite"):
            LithophaneSpec.from_dict({"width_mm": float("nan")})
        with self.assertRaisesRegex(ValueError, "4,000,000 point limit"):
            LithophaneSpec.from_dict({"width_mm": 250.0, "height_mm": 250.0, "pitch_mm": 0.08})
        with self.assertRaisesRegex(ValueError, "rotation_deg"):
            LithophaneSpec.from_dict({"rotation_deg": 45})

    def test_catalog_has_complete_deterministic_active_presets(self):
        catalog = get_preset_catalog()
        planned = [p for p in catalog if p["kind"] != "legacy"]
        active = [p for p in catalog if p["availability"] == "available"]
        self.assertEqual(len(planned), 22)
        self.assertEqual(len(active), 14)
        for preset in active:
            resolved = LithophaneSpec.from_dict(preset["spec"])
            self.assertEqual(resolved.to_dict(), preset["spec"])
            self.assertFalse(resolved.enable_deconvolution)
            self.assertFalse(resolved.enable_dithering)
            self.assertFalse(resolved.add_mouse_ears)
            self.assertEqual(resolved.filament_id, "generic_lithophane_pla_white")

    def test_api_requires_real_supported_image_and_features(self):
        with self.assertRaisesRegex(ValueError, "source photograph is required"):
            generate_lithophane_job(b"", self.spec, self.root)
        with self.assertRaisesRegex(ValueError, "gated"):
            generate_lithophane_job(self.image, {**self.spec, "shape": "cylinder"}, self.root)
        with self.assertRaisesRegex(ValueError, "Unknown filament"):
            generate_lithophane_job(self.image, {**self.spec, "filament_id": "not-real"}, self.root)

    def test_real_image_job_reloads_published_stl(self):
        result = generate_lithophane_job(self.image, self.spec, self.root)
        self.assertEqual(result["status"], "COMPLETED")
        self.assertEqual(result["gates"]["topology_and_dimensions"], "PASS")
        self.assertEqual(result["gates"]["geometry"], "BLOCKED")
        self.assertEqual(result["gates"]["stl_reload"], "PASS")
        self.assertEqual(result["gates"]["3mf_geometry_reload"], "PASS")
        self.assertEqual(result["gates"]["slicer_import"], "BLOCKED")
        self.assertEqual(result["gates"]["blender_evaluated_export"], "BLOCKED")
        self.assertEqual(result["filament"]["filament_id"], "generic_lithophane_pla_white")
        self.assertEqual(result["filament"]["calibration_status"], "uncalibrated_estimate")
        self.assertTrue(result["qa"]["published_stl"]["watertight"])
        self.assertEqual(result["qa"]["published_stl"]["component_count"], 1)
        self.assertTrue((self.root / result["stl_path"]).is_file())
        self.assertTrue((self.root / result["threemf_path"]).is_file())
        self.assertTrue((self.root / "artifacts" / result["task_id"] / "state.json").is_file())
        preview = next(a for a in result["artifacts"] if a["kind"] == "backlit_thickness_preview")
        source = self.root / "artifacts" / result["task_id"] / "rev1" / "source_image.png"
        thickness, _ = process_image_to_thickness(
            source, LithophaneSpec.from_dict(result["spec"]),
            get_filament_profile(result["filament"]["filament_id"]),
        )
        with Image.open(self.root / preview["path"]) as image:
            self.assertEqual(image.mode, "L")
            self.assertEqual(image.size, tuple(result["image"]["grid_size_px"]))
            expected = np.rint(255 * np.exp(-result["filament"]["extinction_coeff_mu"] * thickness)).astype("uint8")
            np.testing.assert_array_equal(np.asarray(image), expected)

    def test_qa_rejects_disconnected_positive_solids(self):
        # Two separate tetrahedra are individually closed but not one product solid.
        tetra = np.array([[0, 0, 0], [1, 0, 0], [0, 1, 0], [0, 0, 1]], dtype=float)
        vertices = np.vstack([tetra, tetra + 3.0])
        faces = np.array([
            [0, 2, 1], [0, 1, 3], [0, 3, 2], [1, 2, 3],
            [4, 6, 5], [4, 5, 7], [4, 7, 6], [5, 6, 7],
        ], dtype=np.int32)
        report = audit_mesh(vertices, faces)
        self.assertEqual(report["status"], "FAIL")
        self.assertEqual(report["component_count"], 2)
        self.assertFalse(report["single_component"])


if __name__ == "__main__":
    unittest.main()
