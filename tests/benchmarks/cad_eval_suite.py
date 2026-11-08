"""Canonical Model-Agnostic CAD Evaluation Suite.

Evaluates that CAD primitives, CSG operations, multi-step recipes,
metrology assertions, and visual inspection operate deterministically,
allowing any AI agent or human developer to reliably produce valid 3D parts.
"""

import tempfile
import unittest
from pathlib import Path
import numpy as np
import trimesh

from blender_core.build123d_backend import Build123dBackend
from blender_core.diagnostics.oracle import verify_mesh_standalone
from blender_core.mcp.context_guard import translate_blender_error


class TestCadEvalSuite(unittest.TestCase):
    def setUp(self):
        self.tmp_dir = tempfile.TemporaryDirectory()
        self.backend = Build123dBackend(Path(self.tmp_dir.name))

    def tearDown(self):
        self.tmp_dir.cleanup()

    def test_benchmark_task1_flanged_bracket(self):
        """Task 1: Parametric 50x30x8mm bracket with corner fillets and center bore."""
        recipe_req = {
            "name": "BenchmarkBracket",
            "recipe": [
                {"op": "box", "name": "base", "dimensions_mm": [50.0, 30.0, 8.0]},
                {"op": "fillet", "target": "base", "radius_mm": 3.0, "filter": "Z"},
                {"op": "cylinder", "name": "bore", "diameter_mm": 6.0, "height_mm": 20.0},
                {"op": "cut", "target": "base", "tool": "bore"},
            ],
        }
        res = self.backend.dispatch("recipe", recipe_req)
        self.assertTrue(res["artifact"]["watertight"])
        stl_path = Path(self.tmp_dir.name) / "build123d" / res["task_id"] / "model.stl"

        # Evaluate through Metrology Oracle
        report = verify_mesh_standalone(stl_path, {
            "expected_dimensions_mm": [50.0, 30.0, 8.0],
            "tolerance_mm": 0.15,
            "must_be_watertight": True,
            "max_non_manifold_edges": 0,
        })
        self.assertTrue(report["success"])
        self.assertTrue(report["passed_all_assertions"], f"Failures: {report['failure_reasons']}")
        self.assertAlmostEqual(report["metrics"]["dimensions_mm"][2], 8.0, delta=0.1)

    def test_benchmark_task2_stepped_bushing(self):
        """Task 2: Stepped bushing (collar diameter 24mm, stem diameter 14mm, through-hole 8mm)."""
        recipe_req = {
            "name": "SteppedBushing",
            "recipe": [
                {"op": "cylinder", "name": "flange", "diameter_mm": 24.0, "height_mm": 6.0},
                {"op": "cylinder", "name": "stem", "diameter_mm": 14.0, "height_mm": 18.0, "location_mm": [0, 0, 12.0]},
                {"op": "fuse", "target": "flange", "tool": "stem"},
                {"op": "cylinder", "name": "center_hole", "diameter_mm": 8.0, "height_mm": 35.0, "location_mm": [0, 0, 9.0]},
                {"op": "cut", "target": "flange", "tool": "center_hole"},
            ],
        }
        res = self.backend.dispatch("recipe", recipe_req)
        stl_path = Path(self.tmp_dir.name) / "build123d" / res["task_id"] / "model.stl"

        report = verify_mesh_standalone(stl_path, {
            "expected_dimensions_mm": [24.0, 24.0, 24.0],
            "tolerance_mm": 0.15,
            "must_be_watertight": True,
            "min_volume_mm3": 2000.0,
        })
        self.assertTrue(report["passed_all_assertions"], f"Failures: {report['failure_reasons']}")

    def test_benchmark_task3_metrology_assertion_rejection(self):
        """Task 3: Oracle reliably catches dimensional drift and non-watertight geometry."""
        # Create an undersized box (40x40x10 instead of 50x50x10)
        box = trimesh.creation.box(extents=[40.0, 40.0, 10.0])
        report = verify_mesh_standalone(box, {
            "expected_dimensions_mm": [50.0, 50.0, 10.0],
            "tolerance_mm": 0.1,
        })
        self.assertFalse(report["passed_all_assertions"])
        self.assertTrue(any("Dimension check failed" in r for r in report["failure_reasons"]))

    def test_benchmark_task4_context_error_translation(self):
        """Task 4: Context guard converts cryptic poll() errors into actionable diagnosis."""
        exc = RuntimeError("Operator bpy.ops.mesh.subdivide.poll() failed, context is incorrect")
        diag = translate_blender_error(exc, operator_name="mesh.subdivide", target_object="Lid")
        self.assertEqual(diag["code"], "CONTEXT_ERROR")
        self.assertIn("Lid", diag["target_object"])
        self.assertTrue(len(diag["actionable_recovery_steps"]) > 0)
        self.assertTrue(any("EDIT mode" in s for s in diag["actionable_recovery_steps"]))


if __name__ == "__main__":
    unittest.main()
