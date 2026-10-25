"""Actual raised-feature geometry, analytic volumes and exported topology."""
import copy
import math
from pathlib import Path
import sys
import tempfile
import unittest
import trimesh
import yaml
from build123d import export_stl

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'pipeline/geometry'))
from additional_protrusions import build_additional_protrusion
from generate import build, SUPPORTED


class AdditionalProtrusionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.entries = {e['id']:e for e in yaml.safe_load((ROOT / 'content/entries.yaml').read_text())}

    def model(self, name):
        entry = self.entries[name]
        p = {d['label'].lower():float(d['value']) for d in entry['sampleDims']}
        return build(entry)[0]

    def test_every_protrusion_entry_is_connected_to_the_production_builder(self):
        for entry in self.entries.values():
            if entry['category'] == 'protrusion':
                self.assertIn(entry['variant'], SUPPORTED, entry['id'])

    def test_analytic_feature_volumes_and_closed_exports(self):
        half_width = 2
        strip_integral = lambda r: half_width * math.sqrt(r*r - half_width**2) + r*r * math.asin(half_width / r)
        wheel_volume = (math.pi * (22**2 - 18**2 + 7**2 - 3**2)
                        + 6 * (strip_integral(18) - strip_integral(7))) * 4 + math.pi * (7**2 - 3**2) * 4
        cases = {
            'ledge':40 * 6 * 24 + 40 * 14 * 4,
            'peg':6000 + math.pi * 4**2 * 12,
            'stud':6000 + math.pi * 5**2 * 20,
            'tongue':12000 + 12 * 6 * 4,
            'locating-pin':6000 + math.pi * 4**2 * 10 + math.pi * 2 * (4**2 + 4*3 + 3**2) / 3,
            'poka-yoke-key':6000 + (20*3 + 12*3 - 3*3) * 8,
            'stiffener':6000 + 36 * 3 * 12,
            'bracket':40 * 24 * 4 + 40 * 4 * 24,
            'cleat':6000 + 28 * 8 * 8,
            'mounting-ear':6000 + 10 * 12 * 5 - math.pi * 3**2 * 5,
            'fin':6000 + 40 * 2 * 20,
            'ridge':6000 + math.pi * 2**2 / 2 * 30,
            'upstand':6000 + 40 * 3 * 12,
            'hub':wheel_volume, 'spoke':wheel_volume,
        }
        for name, volume in cases.items():
            with self.subTest(name=name), tempfile.TemporaryDirectory() as temp:
                shape = self.model(name)
                self.assertTrue(shape.is_valid)
                self.assertEqual(len(shape.solids()), 1)
                self.assertAlmostEqual(shape.volume, volume, delta=1e-5)
                path = Path(temp) / 'final.stl'
                export_stl(shape, path, tolerance=.005, angular_tolerance=.05)
                mesh = trimesh.load_mesh(path, force='mesh')
                self.assertTrue(mesh.is_watertight)
                self.assertTrue(mesh.is_winding_consistent)
                self.assertEqual(len(mesh.split()), 1)
                self.assertAlmostEqual(mesh.volume, volume, delta=volume * .003)
                box = shape.bounding_box()
                for row, expected in zip(mesh.bounds, (tuple(box.min), tuple(box.max))):
                    for actual, bound in zip(row, expected):
                        self.assertAlmostEqual(actual, bound, delta=.02)

    def test_asymmetric_key_mounting_hole_wheel_bore_and_bracket_opening(self):
        probes = {
            'poka-yoke-key': ([(-8, 4, 8), (8, -5, 8)], [(8, 4, 8)]),
            'mounting-ear': ([(29, 5, 2)], [(25, 0, 2)]),
            'spoke': ([(15, 0, 2), (5, 0, 7), (21, 0, 2)], [(0, 0, 2), (13, 7.5, 2)]),
            'bracket': ([(0, 10, 20), (0, 0, 2)], [(0, 0, 20)]),
            'ledge': ([(0, -10, 12), (0, 0, 20)], [(0, -10, 20)]),
            'tongue': ([(25, 0, 5)], [(25, 5, 5)]),
            'locating-pin': ([(2.9, 0, 16.9)], [(3.9, 0, 16.9)]),
            'ridge': ([(0, 0, 6.9)], [(0, 1.9, 6.9)]),
            'upstand': ([(0, 14, 12)], [(0, 0, 12)]),
        }
        for name, (inside, outside) in probes.items():
            shape = self.model(name)
            for point in inside: self.assertTrue(shape.is_inside(point), (name, point))
            for point in outside: self.assertFalse(shape.is_inside(point), (name, point))

    def test_coupled_constraints_reject_disconnected_or_ambiguous_features(self):
        for name, label, value in (
            ('ledge', 'Ledge elevation', 24), ('bracket', 'Thickness', 24),
            ('poka-yoke-key', 'Arm thickness', 12), ('tongue', 'Tongue thickness', 10),
            ('mounting-ear', 'Hole diameter', 10), ('ridge', 'Ridge radius', 5),
            ('locating-pin', 'Tip diameter', 8), ('hub', 'Spoke count', 2),
            ('spoke', 'Rim inner diameter', 44), ('fin', 'Feature width', 30),
            ('spoke', 'Spoke count', 24),
        ):
            entry = copy.deepcopy(self.entries[name])
            next(d for d in entry['sampleDims'] if d['label'] == label)['value'] = value
            p = {d['label'].lower():float(d['value']) for d in entry['sampleDims']}
            with self.subTest(name=name, label=label), self.assertRaises(ValueError):
                build_additional_protrusion(entry, p)

    def test_wheel_variants_keep_separate_spokes_and_the_bore(self):
        for count in (3, 6, 10):
            entry = copy.deepcopy(self.entries['spoke'])
            next(d for d in entry['sampleDims'] if d['label'] == 'Spoke count')['value'] = count
            p = {d['label'].lower():float(d['value']) for d in entry['sampleDims']}
            shape, _ = build_additional_protrusion(entry, p)
            gap_angle = math.pi / count
            self.assertFalse(shape.is_inside((15 * math.cos(gap_angle), 15 * math.sin(gap_angle), 2)))
            self.assertTrue(shape.is_inside((15, 0, 2)))
            self.assertFalse(shape.is_inside((0, 0, 2)))
            self.assertEqual(len(shape.solids()), 1)
