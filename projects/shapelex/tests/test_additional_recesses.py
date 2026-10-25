"""Independent closed-form volumes and probes for recess vocabulary."""
import math
from pathlib import Path
import sys
import tempfile
import unittest
import trimesh
import numpy as np
import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'pipeline/geometry'))
from additional_recesses import build_additional_recess
from generate import build, measure_and_export, SUPPORTED

RECESS_SAMPLES = {
    'u-groove': {'groove radius':3}, 'flute': {'groove radius':2},
    'channel': {'groove width':8, 'groove depth':4},
    'dado': {'groove width':6, 'groove depth':4},
    'chase': {'groove width':12, 'groove depth':8},
    'reveal': {'groove width':2, 'groove depth':2},
    'rabbet': {'rabbet width':8, 'rabbet depth':4},
    'undercut': {'mouth width':4, 'root width':12, 'total depth':6, 'roof thickness':3},
    'relief-groove': {'shaft diameter':20, 'root diameter':16, 'shaft length':30, 'groove start':12, 'groove width':4},
    'neck': {'shaft diameter':20, 'root diameter':12, 'shaft length':30, 'groove start':10, 'groove width':8},
    'gasket-groove': {'centerline length':32, 'centerline width':22, 'corner radius':5, 'groove width':2, 'groove depth':2},
    'spline-groove-woodwork': {'groove depth':8, 'groove height':2, 'groove elevation':5},
    'dimple': {'sphere radius':6, 'dimple depth':2},
    'finger-scoop': {'scoop radius':8}, 'thumb-notch': {'notch radius':6},
    'cavity': {'cavity length':40, 'cavity width':20, 'cavity height':8, 'floor thickness':2},
    'core-out': {'wall thickness':4},
    'label-recess-recesses': {'label length':32, 'label width':20, 'corner radius':1, 'recess depth':1},
    'lead-in-groove': {'mouth width':12, 'end width':6, 'groove length':18, 'groove depth':3},
    'oil-groove': {'groove width':2, 'groove depth':2},
    'drainage-groove': {'groove width':6, 'groove depth':3},
}


class AdditionalRecessTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.entries = {e['id']:e for e in yaml.safe_load((ROOT / 'content/entries.yaml').read_text())}

    def model(self, name, overrides=None):
        base = {} if name in {'neck','relief-groove'} else {'plate length':60, 'plate width':40, 'plate thickness':12}
        p = {**RECESS_SAMPLES[name], **base, **(overrides or {})}
        entry = dict(self.entries[name])
        source = {d['label'].lower():d['value'] for d in entry['sampleDims']}
        self.assertEqual(source, {**RECESS_SAMPLES[name], **base})
        entry['sampleDims'] = [{'label':label, 'value':value, 'unit':'mm'} for label,value in p.items()]
        return build(entry)[0]

    def test_all_recess_terms_have_a_production_builder(self):
        for entry in self.entries.values():
            if entry['category'] == 'recess':
                self.assertIn(entry['variant'], SUPPORTED, entry['id'])

    def test_closed_form_removed_volume_and_actual_exports(self):
        removed = {
            'u-groove':math.pi * 3**2 / 2 * 60, 'flute':math.pi * 2**2 / 2 * 60,
            'channel':60 * 8 * 4, 'dado':40 * 6 * 4, 'chase':60 * 12 * 8,
            'reveal':60 * 2 * 2, 'rabbet':60 * 8 * 4,
            'undercut':60 * (12 * 3 + 4 * 3),
            'gasket-groove':(136 + 20 * math.pi) * 2,
            'spline-groove-woodwork':60 * 8 * 2,
            'dimple':math.pi * 2**2 * (6 - 2 / 3),
            'finger-scoop':math.pi * 8**3 / 3,
            'thumb-notch':math.pi * 6**2 / 2 * 12,
            'cavity':40 * 20 * 8, 'core-out':52 * 32 * 8,
            'label-recess-recesses':(32 * 20 - (4 - math.pi)) * 1,
            'lead-in-groove':(12 + 6) / 2 * 18 * 3,
            'oil-groove':(2 * (60 + 40) - 2**2) * 2,
            'drainage-groove':6 * 3 / 2 * 60,
        }
        volumes = {name:28800 - cut for name,cut in removed.items()}
        volumes['relief-groove'] = math.pi * (10**2 * 30 - (10**2 - 8**2) * 4)
        volumes['neck'] = math.pi * (10**2 * 30 - (10**2 - 6**2) * 8)
        for name, volume in volumes.items():
            with self.subTest(name=name), tempfile.TemporaryDirectory() as temp:
                shape = self.model(name)
                self.assertTrue(shape.is_valid)
                self.assertEqual(len(shape.solids()), 1)
                self.assertAlmostEqual(shape.volume, volume, delta=1e-5)
                record = measure_and_export(self.entries[name], Path(temp))
                path = Path(temp) / 'final.stl'
                mesh = trimesh.load_mesh(path, force='mesh')
                self.assertTrue(mesh.is_watertight)
                self.assertTrue(mesh.is_winding_consistent)
                self.assertEqual(len(mesh.split()), 2 if name == 'cavity' else 1)
                self.assertAlmostEqual(mesh.volume, volume, delta=volume * .003)
                if name in removed:
                    # The small dimple could disappear and still satisfy a
                    # whole-part volume percentage; bind tolerance to the cut.
                    self.assertAlmostEqual(mesh.volume, volume, delta=max(.25, removed[name] * .015))
                self.assertAlmostEqual(record['brepVolumeMm3'], volume, delta=1e-5)
                if name == 'dimple':
                    self.assertGreater(record['exportCleanup']['removedZeroAreaFacets'], 0)
                    self.assertFalse(record['exportCleanup']['rawWatertight'])
                    self.assertTrue((Path(temp) / 'raw-export.stl').is_file())

    def test_enclosed_cavity_core_walls_undercut_lips_and_named_openings(self):
        probes = {
            'cavity': ([(0,0,1), (0,0,11), (25,0,6)], [(0,0,6)]),
            'core-out': ([(0,0,3.9), (28,0,8), (0,18,8)], [(0,0,4.1), (25.9,0,8)]),
            'undercut': ([(0,4,11), (0,0,5)], [(0,4,8), (0,0,11)]),
            'spline-groove-woodwork': ([(0,-16,4), (0,-16,8)], [(0,-16,6)]),
            'gasket-groove': ([(0,0,11), (17.1,0,11)], [(16,0,11)]),
            'dimple': ([(0,0,9.9), (5,0,11.9)], [(0,0,10.1)]),
            'finger-scoop': ([(0,-19,3), (9,-19,11)], [(0,-19,11)]),
            'lead-in-groove': ([(5,-5,11)], [(0,-19,11), (0,-3,11)]),
            'oil-groove': ([(4,4,11)], [(0,4,11), (4,0,11)]),
            'drainage-groove': ([(0,0,8.9), (0,2,10)], [(0,0,9.1)]),
            'relief-groove': ([(9,0,11), (9,0,17)], [(9,0,14)]),
            'neck': ([(9,0,9), (9,0,19)], [(7,0,14)]),
        }
        for name, (inside,outside) in probes.items():
            shape = self.model(name)
            for point in inside: self.assertTrue(shape.is_inside(point), (name,point))
            for point in outside: self.assertFalse(shape.is_inside(point), (name,point))
            with tempfile.TemporaryDirectory() as temp:
                measure_and_export(self.entries[name], Path(temp))
                mesh = trimesh.load_mesh(Path(temp) / 'final.stl', force='mesh')
                self.assertEqual(mesh.contains(np.asarray(inside + outside)).tolist(),
                                 [True] * len(inside) + [False] * len(outside), name)

    def test_impossible_roofs_floors_and_profile_sizes_fail(self):
        for name, override in (
            ('u-groove', {'groove radius':12}), ('rabbet', {'rabbet depth':12}),
            ('undercut', {'mouth width':12}), ('undercut', {'roof thickness':6}),
            ('gasket-groove', {'corner radius':1}), ('spline-groove-woodwork', {'groove elevation':10}),
            ('dimple', {'dimple depth':6}), ('finger-scoop', {'scoop radius':12}),
            ('cavity', {'cavity height':10}), ('core-out', {'wall thickness':20}),
            ('lead-in-groove', {'end width':12}), ('neck', {'root diameter':20}),
        ):
            with self.subTest(name=name, override=override), self.assertRaises(ValueError):
                self.model(name, override)
