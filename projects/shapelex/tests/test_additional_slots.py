"""Independent cut-volume, feature and exported-topology checks."""
import copy
import math
from pathlib import Path
import sys
import tempfile
import unittest
import trimesh
import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'pipeline/geometry'))
from generate import build, measure_and_export, SUPPORTED


class AdditionalSlotTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.entries = {e['id']:e for e in yaml.safe_load((ROOT / 'content/entries.yaml').read_text())}

    def test_exact_removed_volumes_and_independently_reloaded_exports(self):
        # Closed-form cut areas, derived independently of the CAD profiles.
        areas = {
            'window': 30 * 20 - (4 - math.pi) * 2**2,
            'port-cutout-slots': 24 * 10 - (4 - math.pi) * 2**2,
            'access-opening': 36 * 24 - (4 - math.pi) * 3**2,
            'tab-slot': 20 * 4 - (4 - math.pi) * .5**2,
            'notch': 12 * 10, 'relief-cut': 2 * 12,
            'kerf-bending-pattern': 5 * .8 * 50,
            'grommet-hole': math.pi * 8**2, 'finger-hole': math.pi * 11**2,
            'cable-slot': 8 * (18 - 4) + math.pi * 4**2 / 2,
            'knockout': 2 * math.pi * 12 * 1 * (1 - 10 / 180),
            'arc-slot': 20 * 5 * math.pi / 2 + math.pi * 2.5**2,
            'radial-slot': (20 - 4) * 4 + math.pi * 2**2,
            'serpentine-slot': 4 * 20 * 2 + 3 * math.pi * 5 * 2 + math.pi,
            'kerf': .8 * 40 * 4 / 5,
        }
        for name, area in areas.items():
            with self.subTest(name=name), tempfile.TemporaryDirectory() as temp:
                entry = self.entries[name]
                shape, p = build(entry)
                self.assertTrue(shape.is_valid)
                self.assertEqual(len(shape.solids()), 1)
                volume = p['plate width'] * p['plate height'] * 5 - area * 5
                self.assertAlmostEqual(shape.volume, volume, delta=1e-5)
                box = shape.bounding_box()
                self.assertAlmostEqual(box.size.X, p['plate width'], delta=1e-5)
                self.assertAlmostEqual(box.size.Y, p['plate height'], delta=1e-5)
                self.assertAlmostEqual(box.size.Z, 5, delta=1e-5)
                record = measure_and_export(entry, Path(temp))
                mesh = trimesh.load_mesh(Path(temp) / 'final.stl', force='mesh')
                self.assertTrue(mesh.is_watertight)
                self.assertTrue(mesh.is_winding_consistent)
                self.assertEqual(len(mesh.split()), 1)
                self.assertAlmostEqual(mesh.volume, volume, delta=volume * .003)
                self.assertEqual(record['parameters'], p)

    def test_named_cuts_bridges_floors_and_bending_ligaments_exist(self):
        probes = {
            'arc-slot': ([(0, 0, 2)], [(0, 20, 2)]),
            'knockout': ([(12, 0, 2), (0, 0, 2)], [(0, 12, 2)]),
            'serpentine-slot': ([(-10, 10, 2)], [(-15, 0, 2), (-10, 15, 2)]),
            'kerf': ([(0, 0, .5)], [(0, 0, 4)]),
            'kerf-bending-pattern': ([(-12, -25, 2), (-6, 25, 2)], [(-12, 25, 2), (-6, -25, 2)]),
            'cable-slot': ([(5, 19, 2)], [(0, 19, 2), (0, 3, 2)]),
            'notch': ([(8, 19, 2)], [(0, 19, 2)]),
            'relief-cut': ([(2, 19, 2)], [(0, 19, 2)]),
            'radial-slot': ([(0, 0, 2)], [(15 * math.cos(math.pi / 6), 7.5, 2)]),
        }
        for name in ('window', 'port-cutout-slots', 'access-opening', 'tab-slot', 'grommet-hole', 'finger-hole'):
            probes[name] = ([(28, 18, 2)], [(0, 0, 2)])
        for name, (inside, outside) in probes.items():
            shape, _ = build(self.entries[name])
            for point in inside:
                self.assertTrue(shape.is_inside(point), (name, point))
            for point in outside:
                self.assertFalse(shape.is_inside(point), (name, point))

    def test_all_slot_terms_are_supported_and_invalid_coupled_dimensions_fail(self):
        for entry in self.entries.values():
            if entry['category'] == 'slot':
                self.assertIn(entry['variant'], SUPPORTED, entry['id'])
        for name, label, value in (
            ('arc-slot', 'Sweep angle', 180), ('arc-slot', 'Slot width', 40),
            ('window', 'Opening length', 60), ('window', 'Corner radius', 10),
            ('kerf', 'Cut depth', 5), ('knockout', 'Bridge angle', 90),
            ('kerf-bending-pattern', 'Count', 2.5), ('kerf-bending-pattern', 'Cut length', 60),
            ('serpentine-slot', 'Leg count', 1), ('serpentine-slot', 'Slot width', 10),
            ('radial-slot', 'Center radius', 30), ('finger-hole', 'Hole diameter', 40),
        ):
            entry = copy.deepcopy(self.entries[name])
            next(dim for dim in entry['sampleDims'] if dim['label'] == label)['value'] = value
            with self.subTest(name=name, label=label), self.assertRaises(ValueError):
                build(entry)

    def test_serpentine_odd_even_legs_and_alternate_sizes(self):
        for count, width in ((3, 1), (4, 2), (5, 3)):
            entry = copy.deepcopy(self.entries['serpentine-slot'])
            for dim in entry['sampleDims']:
                if dim['label'] == 'Leg count': dim['value'] = count
                if dim['label'] == 'Slot width': dim['value'] = width
            shape, p = build(entry)
            area = count * 20 * width + (count - 1) * math.pi * 5 * width + math.pi * width**2 / 4
            self.assertAlmostEqual(shape.volume, 60 * 40 * 5 - area * 5, delta=1e-5)
            last_x = (count - 1) * 5
            last_y = -10 if count % 2 == 0 else 10
            self.assertFalse(shape.is_inside((last_x, last_y + (-.25 if count % 2 == 0 else .25), 2)))
