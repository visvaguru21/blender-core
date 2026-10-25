"""Measured coverage for the final 18 planar catalogue entries."""
from __future__ import annotations

import math
import sys
import tempfile
import unittest
from pathlib import Path

import numpy as np
import trimesh
import yaml
from build123d import export_stl

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "pipeline" / "geometry"))
from generate import dims
from organic_regions import ORGANIC_NAMES, build_organic_region


class OrganicRegionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.entries = yaml.safe_load((ROOT / "content" / "entries.yaml").read_text(encoding="utf-8"))
        cls.planar = [e for e in cls.entries if e["category"] == "shape-2d" and e["variant"] in ORGANIC_NAMES]

    def test_all_remaining_planar_entries_build_measured_closed_meshes(self):
        self.assertEqual({e["variant"] for e in self.planar}, ORGANIC_NAMES)
        self.assertEqual(len(self.planar), 18)
        with tempfile.TemporaryDirectory() as folder:
            for entry in self.planar:
                with self.subTest(entry=entry["id"]):
                    shape, parameters = build_organic_region(entry, dims(entry))
                    self.assertTrue(shape.is_valid)
                    self.assertEqual(len(shape.solids()), 1)
                    bounds = shape.bounding_box()
                    self.assertAlmostEqual(bounds.size.Z, 1.0, delta=1e-7)
                    self.assertGreater(parameters["profile sampling points"], 6)
                    self.assertLess(parameters["maximum chord error mm"], 0.01)
                    path = Path(folder) / f'{entry["id"]}.stl'
                    export_stl(shape, path, tolerance=0.01, angular_tolerance=0.1)
                    mesh = trimesh.load_mesh(path, force="mesh")
                    self.assertTrue(mesh.is_watertight)
                    self.assertTrue(mesh.is_winding_consistent)
                    self.assertAlmostEqual(mesh.volume, shape.volume, delta=shape.volume * 0.003)
                    np.testing.assert_allclose(mesh.bounds[:, 2], [0, 1], atol=1e-6)
                    if entry["id"] not in {"arbelos", "salinon"}:
                        expected = dims(entry)
                        target_width = expected["overall diameter"] if entry["id"] == "scalloped-circle" else expected["width"]
                        target_height = expected["overall diameter"] if entry["id"] == "scalloped-circle" else expected["height"]
                        self.assertAlmostEqual(bounds.size.X, target_width, delta=1e-6)
                        self.assertAlmostEqual(bounds.size.Y, target_height, delta=1e-6)

    def test_math_forms_keep_distinct_profiles(self):
        by_id = {entry["id"]: entry for entry in self.planar}
        def area(name):
            return build_organic_region(by_id[name], dims(by_id[name]))[0].volume
        self.assertNotAlmostEqual(area("superellipse"), area("squircle"), delta=1e-3)
        self.assertNotAlmostEqual(area("pentagram"), area("hexagram"), delta=1e-3)
        self.assertAlmostEqual(area("arbelos"), math.pi * 10**2, delta=0.04)
        self.assertAlmostEqual(area("salinon"), math.pi * 12.5**2, delta=0.06)

    def test_all_sixty_catalogue_planar_entries_are_measured(self):
        manifest = yaml.safe_load((ROOT / "pipeline" / "output" / "geometry" / "manifest.json").read_text())
        measured = [record for record in manifest["entries"] if record["category"] == "shape-2d"]
        render_ids = {record["id"] for record in manifest["renders"]}
        self.assertEqual(len(measured), 60)
        self.assertTrue(all(record["stlWatertight"] for record in measured))
        self.assertTrue(all(record["id"] in render_ids for record in measured))

    def test_invalid_dimensions_and_unknown_variants_are_rejected(self):
        with self.assertRaises(ValueError):
            build_organic_region({"variant": "heart"}, {"width": 40, "height": 0})
        with self.assertRaises(ValueError):
            build_organic_region({"variant": "ellipse"}, {"width": 40, "height": 32})


if __name__ == "__main__":
    unittest.main()
