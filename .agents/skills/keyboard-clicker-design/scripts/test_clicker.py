"""Run with the repository Python: meaningful validation and checker negative cases."""

import hashlib
from pathlib import Path
import sys
import tempfile
import unittest

import trimesh

sys.path.insert(0, str(Path(__file__).resolve().parent))
from clicker_spec import layout, validate_spec
from verify_exports import check_export


class ClickerContractTests(unittest.TestCase):
    def test_default_presets_have_expected_mount_counts(self):
        spec = validate_spec()
        self.assertEqual([len(layout(spec,n)["centres_mm"]) for n in spec["presets"]], [1,2,4,1])

    def test_invalid_controls_rejected(self):
        bad = [{"mystery": 1}, {"rows": True}, {"columns": 1.5}, {"rows": 0},
               {"height_mm": float("nan")}, {"floor_mm": float("inf")},
               {"cutout_mm": "14.1"}, {"plate_mm": False}, {"keyring": 1},
               {"outline": "star"}, {"presets": []}, {"presets": ["cat","cat"]},
               {"presets": [[]]}, {"coupon_offsets_mm": [0.1,0]},
               {"coupon_offsets_mm": [0,0]}, {"coupon_offsets_mm": [True]},
               {"coupon_offsets_mm": [float("nan")]},
               {"relief_mm": 18, "pitch_mm": 19},
               {"height_mm": 11.5, "floor_mm": 3, "plate_mm": 1.8},
               {"relief_mm": 18, "body_span_mm": 28},
               {"relief_mm": 16, "cutout_mm": 14.5, "plate_mm": 3}]
        for overrides in bad:
            with self.subTest(overrides=overrides), self.assertRaises(ValueError):
                validate_spec(overrides)
        with self.assertRaises(ValueError):
            validate_spec([])

    def test_styling_never_scales_the_switch_interface(self):
        spec = validate_spec({"rows": 3, "columns": 2, "outline": "cat", "body_span_mm": 40})
        self.assertEqual(len(layout(spec,"pebble")["centres_mm"]), 6)
        self.assertEqual(spec["cutout_mm"], 14.1)
        self.assertEqual(spec["plate_mm"], 1.5)

    def test_exact_coupon_boundary_and_independent_defaults(self):
        spec = validate_spec({"cutout_mm": 13.7, "coupon_offsets_mm": [-0.3, 0, 0.3]})
        self.assertEqual(len(spec["coupon_offsets_mm"]), 3)
        spec = validate_spec()
        spec["presets"].clear()
        self.assertEqual(len(validate_spec()["presets"]), 4)

    def test_checker_rejects_watertight_box_without_opening(self):
        mesh = trimesh.creation.box([30,30,12.5])
        mesh.apply_translation([0,0,6.25])
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp)/"missing-hole.stl"
            mesh.export(path)
            record = {"sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
                      "height_mm": 12.5, "width_mm": 30, "floor_mm": 1.8,
                      "plate_mm": 1.5, "cutout_mm": 14.1, "relief_mm": 16.4,
                      "centres_mm": [[0,0]], "ring": None}
            result = check_export(path, record)
        self.assertEqual(result["status"], "FAIL")
        self.assertTrue(any(c["assertion"] == "closed consistent positive-volume solid"
                            and c["status"] == "PASS" for c in result["checks"]))
        self.assertTrue(any("plate opening" in c["assertion"] and c["status"] == "FAIL"
                            for c in result["checks"]))


if __name__ == "__main__":
    unittest.main()
