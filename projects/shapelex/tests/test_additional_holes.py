"""Independent analytic cut volumes and feature probes for hole coupons."""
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
from additional_holes import build_additional_hole
from generate import build

HOLE_SAMPLES = {
    'hole-through-hole': {'hole diameter':8},
    'counterdrill': {'hole diameter':8, 'counterdrill diameter':12, 'straight depth':3, 'cone depth':2},
    'back-spotface': {'hole diameter':8, 'spotface diameter':16, 'spotface depth':2},
    'tap-drill-hole': {'hole diameter':5.5},
    'cross-hole': {'hole diameter':8},
    'angled-hole': {'hole diameter':8, 'axis angle':30},
    'press-fit-hole': {'hole diameter':7.95, 'reference pin diameter':8},
    'heat-set-insert-hole': {'hole diameter':7, 'hole depth':8, 'mouth diameter':8, 'lead depth':.5},
    'nut-trap': {'hole diameter':6, 'across flats':14, 'trap depth':5},
    'drain-hole': {'hole diameter':4, 'x offset':12, 'y offset':8},
    'vent-hole': {'hole diameter':4, 'count':3., 'pitch':10},
    'pin-hole': {'hole diameter':3},
    'center-hole': {'hole diameter':3, 'mouth diameter':10, 'cone depth':3.5, 'pilot depth':6},
    'oblong-hole': {'slot width':8, 'overall length':20},
}


class AdditionalHoleTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.entries = {e['id']:e for e in yaml.safe_load((ROOT / 'content/entries.yaml').read_text())}

    def model(self, name, overrides=None):
        entry = copy.deepcopy(self.entries[name])
        p = {d['label'].lower():float(d['value']) for d in entry['sampleDims']}
        self.assertEqual(p, {**HOLE_SAMPLES[name], 'plate width':40, 'plate height':30, 'plate thickness':12})
        for dimension in entry['sampleDims']:
            if dimension['label'].lower() in (overrides or {}):
                dimension['value'] = overrides[dimension['label'].lower()]
        return build(entry)[0]

    def test_cut_volumes_bounds_and_closed_exports(self):
        removed = {
            'hole-through-hole':math.pi * 4**2 * 12,
            'counterdrill':math.pi * 6**2 * 3 + math.pi * 2 * (6**2 + 6*4 + 4**2) / 3 + math.pi * 4**2 * 7,
            'back-spotface':math.pi * (8**2 * 2 + 4**2 * 10),
            'tap-drill-hole':math.pi * 2.75**2 * 12,
            'cross-hole':math.pi * 4**2 * (12 + 30) - 16 * 4**3 / 3,
            'angled-hole':math.pi * 4**2 * 12 / math.cos(math.pi / 6),
            'press-fit-hole':math.pi * (7.95 / 2)**2 * 12,
            'heat-set-insert-hole':math.pi * 3.5**2 * 7.5 + math.pi * .5 * (4**2 + 4*3.5 + 3.5**2) / 3,
            'nut-trap':math.sqrt(3) * 14**2 / 2 * 5 + math.pi * 3**2 * 7,
            'drain-hole':math.pi * 2**2 * 12,
            'vent-hole':3 * math.pi * 2**2 * 12,
            'pin-hole':math.pi * 1.5**2 * 12,
            'center-hole':math.pi * 1.5**2 * 2.5 + math.pi * 3.5 * (5**2 + 5*1.5 + 1.5**2) / 3,
            'oblong-hole':((20 - 8) * 8 + math.pi * 4**2) * 12,
        }
        for name, cut in removed.items():
            with self.subTest(name=name), tempfile.TemporaryDirectory() as temp:
                shape = self.model(name)
                self.assertTrue(shape.is_valid)
                self.assertEqual(len(shape.solids()), 1)
                expected = 40 * 30 * 12 - cut
                self.assertAlmostEqual(shape.volume, expected, delta=1e-5)
                box = shape.bounding_box()
                self.assertEqual(tuple(round(v, 4) for v in tuple(box.min) + tuple(box.max)), (-20,-15,0,20,15,12))
                path = Path(temp) / 'final.stl'
                export_stl(shape, path, tolerance=.005, angular_tolerance=.05)
                mesh = trimesh.load_mesh(path, force='mesh')
                self.assertTrue(mesh.is_watertight)
                self.assertTrue(mesh.is_winding_consistent)
                self.assertEqual(len(mesh.split()), 1)
                self.assertAlmostEqual(mesh.volume, expected, delta=expected * .003)

    def test_far_side_spotface_cone_transition_intersection_and_insert_floor(self):
        probes = {
            'back-spotface': ([(6,0,10)], [(6,0,1), (0,0,6)]),
            'counterdrill': ([(5.5,0,8), (5,0,6)], [(5,0,10), (4.5,0,8)]),
            'cross-hole': ([(8,0,6)], [(0,0,6), (0,14,6), (0,0,11)]),
            'heat-set-insert-hole': ([(0,0,3), (3.9,0,11.6)], [(0,0,5), (3.8,0,11.9)]),
            'nut-trap': ([(7.5,6,11), (6,0,6)], [(6,0,10), (0,0,1)]),
            'center-hole': ([(0,0,5), (4.5,0,10)], [(0,0,7), (4.5,0,11.8)]),
            'drain-hole': ([(0,0,6)], [(12,-8,6)]),
            'vent-hole': ([(5,0,6)], [(-10,0,6), (0,0,6), (10,0,6)]),
            'angled-hole': ([(10,0,11)], [(0,0,6), (3.2,0,11.8)]),
            'oblong-hole': ([(9,5,6)], [(9,0,6), (0,0,6)]),
        }
        for name, (inside, outside) in probes.items():
            shape = self.model(name)
            for point in inside: self.assertTrue(shape.is_inside(point), (name,point))
            for point in outside: self.assertFalse(shape.is_inside(point), (name,point))

    def test_invalid_depths_angles_fit_examples_and_overlapping_vents_fail(self):
        for name, override in (
            ('counterdrill', {'cone depth':10}), ('back-spotface', {'spotface diameter':8}),
            ('cross-hole', {'hole diameter':12}), ('angled-hole', {'axis angle':75}),
            ('heat-set-insert-hole', {'hole depth':12}), ('nut-trap', {'across flats':30}),
            ('center-hole', {'pilot depth':3.5}), ('oblong-hole', {'overall length':40}),
            ('vent-hole', {'count':2.5}), ('vent-hole', {'pitch':4}),
            ('press-fit-hole', {'reference pin diameter':7.95}), ('drain-hole', {'x offset':18}),
        ):
            with self.subTest(name=name, override=override), self.assertRaises(ValueError):
                self.model(name, override)
