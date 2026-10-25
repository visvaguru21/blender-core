"""Independent analytic measurements for the remaining standalone solids."""
import copy
import math
from pathlib import Path
import sys
import tempfile
import unittest
import trimesh
import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'pipeline' / 'geometry'))
from generate import build, measure_and_export, SUPPORTED
from additional_solids import accurate_brep_volume


class AdditionalSolidTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.entries = {e['id']:e for e in yaml.safe_load((ROOT / 'content' / 'entries.yaml').read_text())}

    def test_remaining_solids_have_analytic_bounds_volume_and_closed_exports(self):
        delta = 15 - 8
        onion_volume = math.pi * (8 * (8**2 + 5 * 8 * delta / 3 + 11 * delta**2 / 15)
                                  + (24 - 8) * 15**2 * 17 / 35)
        cases = {
            'ellipsoid':((-20, -15, -10, 20, 15, 10), 4 * math.pi * 20 * 15 * 10 / 3),
            'hyperboloid':((-15, -15, -20, 15, 15, 20), math.pi * 40 * (8**2 + (15**2 - 8**2) / 3)),
            'ovoid-solid':((-12, -12, -10, 12, 12, 18), 2 * math.pi * 12**2 * (10 + 18) / 3),
            'onion-dome':((-15, -15, 0, 15, 15, 24), onion_volume),
        }
        for name, (bounds, volume) in cases.items():
            with self.subTest(name=name), tempfile.TemporaryDirectory() as temp:
                shape, _ = build(self.entries[name])
                self.assertTrue(shape.is_valid)
                self.assertEqual(len(shape.solids()), 1)
                self.assertAlmostEqual(accurate_brep_volume(shape), volume, delta=1e-5)
                box = shape.bounding_box()
                for actual, expected in zip(tuple(box.min) + tuple(box.max), bounds):
                    self.assertAlmostEqual(actual, expected, delta=1e-5)
                record = measure_and_export(self.entries[name], Path(temp))
                self.assertAlmostEqual(record['brepVolumeMm3'], volume, delta=1e-5)
                mesh = trimesh.load_mesh(Path(temp) / 'final.stl', force='mesh')
                self.assertTrue(mesh.is_watertight)
                self.assertTrue(mesh.is_winding_consistent)
                self.assertAlmostEqual(mesh.volume, volume, delta=volume * .003)

    def test_cross_sections_have_actual_waist_and_asymmetric_ovoid_ends(self):
        hyperboloid, _ = build(self.entries['hyperboloid'])
        self.assertTrue(hyperboloid.is_inside((7.9, 0, 0)))
        self.assertFalse(hyperboloid.is_inside((8.1, 0, 0)))
        self.assertTrue(hyperboloid.is_inside((14, 0, 19.5)))
        ovoid, _ = build(self.entries['ovoid-solid'])
        self.assertTrue(ovoid.is_inside((0, 0, 17.9)))
        self.assertFalse(ovoid.is_inside((0, 0, -10.1)))
        self.assertTrue(ovoid.is_inside((11.9, 0, 0)))
        self.assertFalse(ovoid.is_inside((12.1, 0, 0)))

    def test_all_solid_terms_have_builders_and_impossible_dimensions_fail(self):
        for entry in self.entries.values():
            if entry['category'] == 'solid':
                self.assertIn(entry['variant'], SUPPORTED, entry['id'])
        for name, label, value in (
            ('ellipsoid', 'X diameter', 0), ('hyperboloid', 'Rim diameter', 16),
            ('ovoid-solid', 'Lower height', 18), ('onion-dome', 'Shoulder height', 24),
        ):
            entry = copy.deepcopy(self.entries[name])
            next(dim for dim in entry['sampleDims'] if dim['label'] == label)['value'] = value
            with self.subTest(name=name), self.assertRaises(ValueError):
                build(entry)
