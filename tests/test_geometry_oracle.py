"""Unit tests for blender_core.diagnostics.oracle."""

import unittest
import numpy as np
import trimesh

from blender_core.diagnostics.oracle import verify_mesh_standalone, verify_mesh_in_blender


class TestGeometryOracle(unittest.TestCase):
    def setUp(self):
        # Create a watertight box: 60 x 40 x 10 mm centered on origin
        self.box_mesh = trimesh.creation.box(extents=[60.0, 40.0, 10.0])
        # Shift so it rests on Z=0: min Z becomes 0.0, max Z becomes 10.0
        self.box_mesh.apply_translation([0.0, 0.0, 5.0])

        # Create an open surface (non-watertight grid)
        vertices = np.array([
            [0.0, 0.0, 0.0],
            [10.0, 0.0, 0.0],
            [10.0, 10.0, 0.0],
            [0.0, 10.0, 0.0],
        ])
        faces = np.array([[0, 1, 2], [0, 2, 3]])
        self.open_mesh = trimesh.Trimesh(vertices=vertices, faces=faces, process=False)

    def test_watertight_box_metrics(self):
        report = verify_mesh_standalone(self.box_mesh)
        self.assertTrue(report["success"])
        metrics = report["metrics"]
        self.assertTrue(metrics["is_watertight"])
        self.assertEqual(metrics["non_manifold_edges"], 0)
        self.assertEqual(metrics["open_boundary_loops"], 0)
        # Check dimensions
        np.testing.assert_allclose(metrics["dimensions_mm"], [60.0, 40.0, 10.0], atol=1e-3)
        self.assertAlmostEqual(metrics["bbox_min_mm"][2], 0.0, places=3)
        self.assertAlmostEqual(metrics["bbox_max_mm"][2], 10.0, places=3)
        self.assertAlmostEqual(metrics["volume_mm3"], 60.0 * 40.0 * 10.0, delta=1.0)

    def test_assertions_pass_when_matching(self):
        assertions = {
            "expected_dimensions_mm": [60.0, 40.0, 10.0],
            "tolerance_mm": 0.1,
            "must_be_watertight": True,
            "rests_on_z_zero": True,
            "min_volume_mm3": 20000.0,
        }
        report = verify_mesh_standalone(self.box_mesh, assertions)
        self.assertTrue(report["success"])
        self.assertTrue(report["passed_all_assertions"])
        self.assertEqual(len(report["failure_reasons"]), 0)

    def test_dimension_assertion_failure(self):
        assertions = {
            "expected_dimensions_mm": [50.0, 40.0, 10.0],  # expected 50 instead of 60
            "tolerance_mm": 0.1,
        }
        report = verify_mesh_standalone(self.box_mesh, assertions)
        self.assertTrue(report["success"])
        self.assertFalse(report["passed_all_assertions"])
        self.assertTrue(any("Dimension check failed" in reason for reason in report["failure_reasons"]))

    def test_open_mesh_watertight_assertion_failure(self):
        assertions = {"must_be_watertight": True}
        report = verify_mesh_standalone(self.open_mesh, assertions)
        self.assertTrue(report["success"])
        self.assertFalse(report["passed_all_assertions"])
        self.assertFalse(report["metrics"]["is_watertight"])
        self.assertTrue(any("Watertightness check failed" in reason for reason in report["failure_reasons"]))

    def test_rests_on_z_zero_failure(self):
        # Shift box up so bottom Z is 5.0
        elevated_box = self.box_mesh.copy()
        elevated_box.apply_translation([0.0, 0.0, 5.0])
        assertions = {"rests_on_z_zero": True, "tolerance_mm": 0.1}
        report = verify_mesh_standalone(elevated_box, assertions)
        self.assertTrue(report["success"])
        self.assertFalse(report["passed_all_assertions"])
        self.assertTrue(any("Base alignment check failed" in reason for reason in report["failure_reasons"]))

    def test_overhang_angle_and_skipped_wall_thickness(self):
        report = verify_mesh_standalone(self.box_mesh)
        self.assertTrue(report["success"])
        # Bottom face of a box points straight down (-Z), so max overhang angle should be 90 degrees
        self.assertAlmostEqual(report["metrics"]["max_overhang_angle_deg"], 90.0, delta=1.0)

        # Test skipped wall thickness assertion when None
        metrics_without_thickness = dict(report["metrics"])
        metrics_without_thickness["min_wall_thickness_mm"] = None
        from blender_core.diagnostics.oracle import _evaluate_assertions_on_metrics
        res = _evaluate_assertions_on_metrics(metrics_without_thickness, {"min_wall_thickness_mm": 1.0})
        self.assertTrue(res["passed_all_assertions"])
        self.assertEqual(res["assertion_results"][0]["status"], "SKIPPED")

    def test_verify_in_blender_without_bpy_fails_gracefully(self):
        report = verify_mesh_in_blender("Cube")
        self.assertFalse(report["success"])
        self.assertIn("bpy", report["error"].lower())


if __name__ == "__main__":
    unittest.main()

