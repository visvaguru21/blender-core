"""Unit tests for Build123dBackend recipe execution."""

import tempfile
import unittest
from pathlib import Path

from blender_core.build123d_backend import Build123dBackend


class TestBuild123dRecipe(unittest.TestCase):
    def setUp(self):
        self.tmp_dir = tempfile.TemporaryDirectory()
        self.backend = Build123dBackend(Path(self.tmp_dir.name))

    def tearDown(self):
        self.tmp_dir.cleanup()

    def test_multi_step_bracket_recipe(self):
        recipe_req = {
            "name": "FilletedBracketWithHole",
            "recipe": [
                {"op": "box", "name": "plate", "dimensions_mm": [50.0, 30.0, 8.0]},
                {"op": "fillet", "target": "plate", "radius_mm": 2.5, "filter": "Z"},
                {"op": "cylinder", "name": "cutter", "diameter_mm": 5.0, "height_mm": 16.0},
                {"op": "cut", "target": "plate", "tool": "cutter"},
            ],
        }
        res = self.backend.dispatch("recipe", recipe_req)
        self.assertIn("task_id", res)
        artifact = res["artifact"]
        self.assertTrue(artifact["watertight"])
        self.assertEqual(artifact["topology_status"], "PASS")
        self.assertGreater(artifact["triangle_count"], 0)
        self.assertGreater(artifact["volume_mm3"], 1000.0)

    def test_chamfer_recipe(self):
        recipe_req = {
            "name": "ChamferedCube",
            "recipe": [
                {"op": "box", "name": "cube", "dimensions_mm": [20.0, 20.0, 20.0]},
                {"op": "chamfer", "target": "cube", "radius_mm": 1.5, "filter": "Z"},
            ],
        }
        res = self.backend.dispatch("build", recipe_req)
        self.assertTrue(res["artifact"]["watertight"])

    def test_union_recipe(self):
        recipe_req = {
            "name": "CompositePin",
            "recipe": [
                {"op": "box", "name": "base", "dimensions_mm": [20.0, 20.0, 5.0]},
                {"op": "cylinder", "name": "pin", "diameter_mm": 6.0, "height_mm": 15.0, "location_mm": [0, 0, 10.0]},
                {"op": "fuse", "target": "base", "tool": "pin"},
            ],
        }
        res = self.backend.dispatch("recipe", recipe_req)
        self.assertTrue(res["artifact"]["watertight"])

    def test_empty_recipe_raises_error(self):
        with self.assertRaises(ValueError) as ctx:
            self.backend.dispatch("recipe", {"recipe": []})
        self.assertIn("non-empty", str(ctx.exception))


if __name__ == "__main__":
    unittest.main()

