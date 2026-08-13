import os
import unittest
from model_qa.primitive_detection import detect_primitives, generate_build123d_code


class TestPrimitiveDetection(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        base_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", ".."))
        cls.fixtures_dir = os.path.join(base_dir, "tests", "fixtures")

    def test_detect_cube_primitives(self):
        cube_path = os.path.join(self.fixtures_dir, "golden_cube_manifold.stl")
        prims = detect_primitives(cube_path)
        self.assertEqual(prims["bounding_box"]["width"], 50.0)
        self.assertEqual(prims["bounding_box"]["length"], 50.0)
        self.assertEqual(prims["bounding_box"]["height"], 50.0)

    def test_generate_code(self):
        cube_path = os.path.join(self.fixtures_dir, "golden_cube_manifold.stl")
        prims = detect_primitives(cube_path)
        code = generate_build123d_code(prims)
        self.assertIn("from build123d import", code)
        self.assertIn("def build_model(output_dir):", code)
        self.assertIn("Box(width, length, height)", code)


if __name__ == "__main__":
    unittest.main()
