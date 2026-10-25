"""Analytic checks for the reusable architectural molding profile family."""
from pathlib import Path
import sys
import tempfile
import unittest
import math

import trimesh
import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "pipeline" / "geometry"))
from generate import SUPPORTED, build, measure_and_export


class ArchitectureProfileTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        entries = yaml.safe_load((ROOT / "content" / "entries.yaml").read_text())
        cls.entries = {entry["id"]: entry for entry in entries}

    def test_molding_profiles_match_analytic_brep_and_stl_measurements(self):
        radius, length = 8.0, 24.0
        band_length = 40.0
        pi = 3.141592653589793
        cases = {
            "quarter-round": ("convex quarter-circle", (0, 0, 0, radius, radius, length), pi * radius**2 * length / 4),
            "ovolo-molding": ("convex quarter-circle", (0, 0, 0, radius, radius, length), pi * radius**2 * length / 4),
            "cove-molding": ("concave quarter-circle", (0, 0, 0, radius, radius, length), radius**2 * (1 - pi / 4) * length),
            "cavetto": ("concave quarter-circle", (0, 0, 0, radius, radius, length), radius**2 * (1 - pi / 4) * length),
            "torus-molding": ("semicircular bead", (-radius, 0, 0, radius, radius, length), pi * radius**2 * length / 2),
            "astragal": ("semicircular bead", (-radius, 0, 0, radius, radius, length), pi * radius**2 * length / 2),
            "fillet-molding-band": ("rectangular band", (-12, -4, 0, 12, 4, band_length), 24 * 8 * band_length),
        }
        for entry_id, (profile, bounds, volume) in cases.items():
            with self.subTest(entry=entry_id), tempfile.TemporaryDirectory() as temp:
                entry = self.entries[entry_id]
                self.assertIn(entry["variant"], SUPPORTED)
                shape, parameters = build(entry)
                self.assertTrue(shape.is_valid)
                self.assertEqual(len(shape.solids()), 1)
                self.assertEqual(parameters["profile"], profile)
                box = shape.bounding_box()
                actual_bounds = (box.min.X, box.min.Y, box.min.Z, box.max.X, box.max.Y, box.max.Z)
                for actual, expected in zip(actual_bounds, bounds):
                    self.assertAlmostEqual(actual, expected, delta=1e-6)
                self.assertAlmostEqual(shape.volume, volume, delta=max(1e-6, volume * 1e-8))

                record = measure_and_export(entry, Path(temp) / entry_id)
                mesh = trimesh.load_mesh(Path(temp) / entry_id / "final.stl", force="mesh")
                self.assertTrue(mesh.is_watertight)
                self.assertAlmostEqual(record["brepVolumeMm3"], volume, delta=max(1e-5, volume * 1e-8))
                self.assertAlmostEqual(mesh.volume, volume, delta=max(0.2, volume * 0.003))
                expected_length = next(item["value"] for item in entry["sampleDims"] if item["label"] == "Molding length")
                self.assertEqual(record["parameters"]["molding length"], expected_length)

    def test_molding_dimensions_are_bound_and_nonpositive_values_are_rejected(self):
        original, _ = build(self.entries["quarter-round"])
        changed = dict(self.entries["quarter-round"])
        changed["sampleDims"] = [dict(item) for item in changed["sampleDims"]]
        next(item for item in changed["sampleDims"] if item["label"] == "Radius")["value"] = 10
        larger, _ = build(changed)
        self.assertGreater(larger.volume, original.volume)

        for entry_id, label in (("quarter-round", "Radius"), ("quarter-round", "Molding length"),
                                ("fillet-molding-band", "Band width")):
            invalid = dict(self.entries[entry_id])
            invalid["sampleDims"] = [dict(item) for item in invalid["sampleDims"]]
            next(item for item in invalid["sampleDims"] if item["label"] == label)["value"] = 0
            with self.subTest(entry=entry_id, dimension=label), self.assertRaises(ValueError):
                build(invalid)

    def test_extended_architecture_profiles_match_analytic_sections(self):
        pi = math.pi
        cases = {
            "cyma-recta": ((0, 0, 0, 8, 16, 24), 8 * 16 / 2 * 24),
            "cyma-reversa": ((0, 0, 0, 8, 16, 24), 8 * 16 / 2 * 24),
            "scotia": ((0, -16, 0, 16, 0, 24), 1.6 * 8**2 * 24),
            "dentil-molding": ((-3, -4, -30, 3, 4, 30), 2318.4),
            "crown-molding": ((-18, -12, 0, 18, 12, 60), 36 * 24 * 60),
            "cornice": ((-20, -12.5, 0, 20, 12.5, 60), 40 * 25 * 60),
            "baseboard": ((-9, -50, 0, 9, 50, 60), 18 * 100 * 60),
            "chair-rail": ((-9, -7, 0, 9, 7, 60), 18 * 14 * 60),
            "picture-rail": ((-11, -7, 0, 11, 7, 60), 22 * 14 * 60),
            "casing": ((-7, -40, 0, 7, 40, 60), 14 * 80 * 60),
            "plinth-block": ((-12, -18, 0, 12, 18, 18), 24 * 36 * 18),
            "frieze": ((-20, -10, 0, 20, 10, 60), 40 * 20 * 60),
            "fascia": ((-9, -18, 0, 9, 18, 60), 18 * 36 * 60),
            "sill": ((-20, -9, 0, 20, 9, 60), 40 * 18 * 60),
        }
        for entry_id, (bounds, volume) in cases.items():
            with self.subTest(entry=entry_id), tempfile.TemporaryDirectory() as temp:
                entry = self.entries[entry_id]
                shape, parameters = build(entry)
                self.assertTrue(shape.is_valid, entry_id)
                self.assertEqual(len(shape.solids()), 1, entry_id)
                actual = shape.bounding_box()
                measured_bounds = (actual.min.X, actual.min.Y, actual.min.Z, actual.max.X, actual.max.Y, actual.max.Z)
                for observed, expected in zip(measured_bounds, bounds):
                    self.assertAlmostEqual(observed, expected, delta=1e-5)
                self.assertAlmostEqual(shape.volume, volume, delta=max(1e-5, volume * 1e-8))
                record = measure_and_export(entry, Path(temp) / entry_id)
                mesh = trimesh.load_mesh(Path(temp) / entry_id / "final.stl", force="mesh")
                self.assertTrue(mesh.is_watertight, entry_id)
                self.assertEqual(record["stlWatertight"], True)
                self.assertAlmostEqual(record["brepVolumeMm3"], volume, delta=max(1e-5, volume * 1e-8))
                self.assertAlmostEqual(mesh.volume, volume, delta=max(2.0, volume * 0.003))
                if entry_id == "dentil-molding":
                    self.assertEqual(parameters["dentil count"], 7)

    def test_extended_architecture_profiles_reject_impossible_dimensions(self):
        for entry_id, label, value in (
            ("cyma-recta", "Radius", 0),
            ("crown-molding", "Profile width", 0),
            ("dentil-molding", "Block gap", -1),
            ("dentil-molding", "Molding length", 4),
        ):
            entry = {**self.entries[entry_id], "sampleDims": [dict(item) for item in self.entries[entry_id]["sampleDims"]]}
            next(item for item in entry["sampleDims"] if item["label"] == label)["value"] = value
            with self.subTest(entry=entry_id, dimension=label), self.assertRaises(ValueError):
                build(entry)

    def test_arch_profiles_have_clear_openings_and_dimension_bound_stl(self):
        ids = (
            "semicircular-arch", "segmental-arch", "pointed-arch", "lancet-arch",
            "ogee-arch", "horseshoe-arch", "elliptical-arch", "tudor-arch",
            "flat-arch", "basket-handle-arch", "parabolic-arch",
        )
        for entry_id in ids:
            with self.subTest(entry=entry_id), tempfile.TemporaryDirectory() as temp:
                entry = self.entries[entry_id]
                shape, parameters = build(entry)
                self.assertTrue(shape.is_valid, entry_id)
                self.assertEqual(len(shape.solids()), 1, entry_id)
                span = parameters["span"]
                rise = parameters["rise"]
                depth = parameters["depth"]
                wall = parameters["wall thickness"]
                self.assertFalse(shape.is_inside((span / 2, rise / 2, depth / 2)), entry_id)
                self.assertTrue(shape.is_inside((span / 2, rise - wall / 2, depth / 2)), entry_id)
                bounds = shape.bounding_box()
                self.assertAlmostEqual(bounds.min.Z, 0, delta=1e-6)
                self.assertAlmostEqual(bounds.max.Z, depth, delta=1e-6)
                self.assertAlmostEqual(bounds.max.Y, rise, delta=1e-5)
                record = measure_and_export(entry, Path(temp) / entry_id)
                mesh = trimesh.load_mesh(Path(temp) / entry_id / "final.stl", force="mesh")
                self.assertTrue(mesh.is_watertight, entry_id)
                self.assertEqual(record["stlWatertight"], True)
                self.assertAlmostEqual(mesh.volume, shape.volume, delta=max(2.0, shape.volume * 0.003))

    def test_arch_dimensions_change_opening_wall_and_volume(self):
        original = self.entries["segmental-arch"]
        base, _ = build(original)
        changed = {**original, "sampleDims": [dict(item) for item in original["sampleDims"]]}
        next(item for item in changed["sampleDims"] if item["label"] == "Depth")["value"] = 18
        deeper, _ = build(changed)
        self.assertAlmostEqual(deeper.volume, base.volume * 1.5, delta=base.volume * 1e-7)
        changed = {**original, "sampleDims": [dict(item) for item in original["sampleDims"]]}
        next(item for item in changed["sampleDims"] if item["label"] == "Wall thickness")["value"] = 6
        thicker, _ = build(changed)
        self.assertGreater(thicker.volume, base.volume)
        invalid = {**self.entries["semicircular-arch"], "sampleDims": [dict(item) for item in self.entries["semicircular-arch"]["sampleDims"]]}
        next(item for item in invalid["sampleDims"] if item["label"] == "Rise")["value"] = 16
        with self.assertRaises(ValueError):
            build(invalid)

    def test_columns_turnings_and_railings_have_measured_components(self):
        cases = {
            "column": (-10, -10, 0, 10, 10, 60),
            "fluted-column": (-10, -10, 0, 10, 10, 60),
            "column-base": (-12, -12, 0, 12, 12, 12),
            "capital": (-12, -12, 0, 12, 12, 12),
            "pilaster": (-9, 0, 0, 9, 8, 60),
            "balustrade": (-32, -2, 0, 32, 2, 32),
            "baluster": (-5, -5, 0, 5, 5, 36),
            "newel-post": (-7, -7, 0, 7, 7, 40),
        }
        for entry_id, bounds in cases.items():
            with self.subTest(entry=entry_id), tempfile.TemporaryDirectory() as temp:
                entry = self.entries[entry_id]
                shape, parameters = build(entry)
                self.assertTrue(shape.is_valid, entry_id)
                self.assertEqual(len(shape.solids()), 1, entry_id)
                box = shape.bounding_box()
                actual = (box.min.X, box.min.Y, box.min.Z, box.max.X, box.max.Y, box.max.Z)
                for observed, expected in zip(actual, bounds):
                    self.assertAlmostEqual(observed, expected, delta=1e-5)
                if entry_id == "fluted-column":
                    self.assertEqual(parameters["flute count"], 8)
                    self.assertFalse(shape.is_inside((5.4, 0, 30)))
                    self.assertTrue(shape.is_inside((3, 0, 30)))
                if entry_id == "baluster":
                    self.assertTrue(shape.is_inside((0, 0, 18)))
                if entry_id == "balustrade":
                    self.assertEqual(parameters["baluster count"], 6)
                    self.assertFalse(shape.is_inside((-12, 0, 16)))
                record = measure_and_export(entry, Path(temp) / entry_id)
                mesh = trimesh.load_mesh(Path(temp) / entry_id / "final.stl", force="mesh")
                self.assertTrue(mesh.is_watertight, entry_id)
                self.assertEqual(record["stlWatertight"], True)
                self.assertAlmostEqual(mesh.volume, shape.volume, delta=max(2.0, shape.volume * 0.003))


if __name__ == "__main__":
    unittest.main()
