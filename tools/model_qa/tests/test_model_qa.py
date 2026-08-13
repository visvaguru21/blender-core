import json
import os
import unittest
from model_qa.topology import inspect_topology
from model_qa.printability import check_p1s_printability
from model_qa.reporter import build_validation_report


class TestModelQA(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        # Locate tests/fixtures relative to workspace root
        base_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", ".."))
        cls.fixtures_dir = os.path.join(base_dir, "tests", "fixtures")
        expected_path = os.path.join(cls.fixtures_dir, "expected_metrics.json")
        with open(expected_path, "r", encoding="utf-8") as f:
            cls.expected = json.load(f)

    def test_golden_cube_manifold(self):
        filename = "golden_cube_manifold.stl"
        path = os.path.join(self.fixtures_dir, filename)
        exp = self.expected[filename]

        top = inspect_topology(path)
        self.assertEqual(top["is_watertight"], exp["is_watertight"])
        self.assertEqual(top["non_manifold_edges"], exp["non_manifold_edges"])
        self.assertAlmostEqual(top["bbox_extents"][0], exp["bbox_extents"][0], delta=0.5)

        printability = check_p1s_printability(path)
        self.assertEqual(printability["overall"], exp["g4_status"])

    def test_golden_oversized_box(self):
        filename = "golden_oversized_box.stl"
        path = os.path.join(self.fixtures_dir, filename)
        exp = self.expected[filename]

        printability = check_p1s_printability(path)
        self.assertEqual(printability["overall"], exp["g4_status"])
        self.assertEqual(printability["checks"][0]["status"], "FAIL")

    def test_golden_open_surface(self):
        filename = "golden_open_surface.stl"
        path = os.path.join(self.fixtures_dir, filename)
        exp = self.expected[filename]

        top = inspect_topology(path)
        self.assertEqual(top["is_watertight"], exp["is_watertight"])

        report = build_validation_report("test_task", path)
        self.assertEqual(report["overall"], exp["g3_status"])


if __name__ == "__main__":
    unittest.main()
