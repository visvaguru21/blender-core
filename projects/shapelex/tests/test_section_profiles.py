"""Independent area, feature and STL checks for the section catalogue."""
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
from generate import build, measure_and_export
from section_profiles import SECTION_VARIANTS


class SectionProfileTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.entries = {e['id']: e for e in yaml.safe_load((ROOT / 'content' / 'entries.yaml').read_text())}

    def test_all_twenty_four_new_sections_reload_with_analytic_volume(self):
        bulb_overlap = 4.5 + 1.5 * math.sqrt(16 - 1.5**2) + 16 * math.asin(1.5 / 4)
        areas = {
            'equal-angle':111, 'unequal-angle':141, 'h-section':306,
            'c-section':216, 'u-section':234, 'lipped-channel':148,
            'z-section':153, 'hat-section':152,
            'rectangular-hollow-section':184, 'square-hollow-section':184,
            'circular-hollow-section':math.pi * (12**2 - 9**2),
            'oval-tube':math.pi * (15 * 10 - 13 * 8),
            'round-bar':math.pi * 10**2, 'square-bar':400, 'flat-bar':150,
            'hexagonal-bar':math.sqrt(3) / 2 * 20**2,
            'half-round-bar':math.pi * 12**2 / 2,
            'bulb-flat':90 + math.pi * 16 - bulb_overlap,
            't-slot-extrusion-profile':1600 - 4 * (6 * 6 + 10 * 4) - math.pi * 3**2,
            'v-slot-extrusion-profile':1600 - 4 * (6 * 6 + 10 * 4 + 9) - math.pi * 3**2,
            'strut-channel':148 - 2 * (6 * 8 + math.pi * 3**2) * 2 / 40,
            'sigma-section':4 * (12 + 7.5 + math.hypot(12, 7.5)),
            'rail-section':312,
            'corrugated-profile':20 + 8 * math.hypot(2.5, 8),
        }
        self.assertEqual({self.entries[name]['variant'] for name in areas}, SECTION_VARIANTS)
        for name, area in areas.items():
            with self.subTest(name=name), tempfile.TemporaryDirectory() as temp:
                entry = self.entries[name]
                shape, parameters = build(entry)
                self.assertTrue(shape.is_valid)
                self.assertEqual(len(shape.solids()), 1)
                self.assertAlmostEqual(shape.volume, area * 40, delta=1e-5)
                self.assertAlmostEqual(shape.bounding_box().size.Z, 40, delta=1e-6)
                measure_and_export(entry, Path(temp))
                mesh = trimesh.load_mesh(Path(temp) / 'final.stl', force='mesh')
                self.assertTrue(mesh.is_watertight)
                self.assertTrue(mesh.is_winding_consistent)
                self.assertAlmostEqual(mesh.volume, area * 40, delta=max(2, area * 40 * .003))

    def test_openings_lips_bores_and_back_slots_are_actual_geometry(self):
        probes = {
            'u-section':([(0, -14, 0), (11, 0, 0)], [(0, 0, 0), (0, 14, 0)]),
            'c-section':([(-11, 0, 0), (0, 14, 0)], [(0, 0, 0), (11, 0, 0)]),
            'lipped-channel':([(-12, 9, 0)], [(0, 9, 0), (0, 0, 0)]),
            'rectangular-hollow-section':([(14, 0, 0)], [(0, 0, 0), (12.9, 0, 0)]),
            'oval-tube':([(14, 0, 0), (0, 9, 0)], [(0, 0, 0), (12.9, 0, 0)]),
            't-slot-extrusion-profile':([(18, 4, 0), (0, 4, 0)], [(18, 0, 0), (12, 4, 0), (0, 0, 0)]),
            'v-slot-extrusion-profile':([(18, 5, 0)], [(19.99, 5.9, 0), (12, 4, 0), (0, 0, 0)]),
            'strut-channel':([(0, -9, 0), (-12, 9, 0)], [(0, -9, 10), (0, -9, -10), (0, 9, 0)]),
        }
        for name, (inside, outside) in probes.items():
            shape, _ = build(self.entries[name])
            for point in inside:
                self.assertTrue(shape.is_inside(point), f'{name}: missing material at {point}')
            for point in outside:
                self.assertFalse(shape.is_inside(point), f'{name}: missing opening at {point}')

    def test_length_variants_preserve_section_area_and_invalid_coupled_dimensions_fail(self):
        for entry in self.entries.values():
            if entry['variant'] not in SECTION_VARIANTS:
                continue
            original, _ = build(entry)
            changed = copy.deepcopy(entry)
            next(dim for dim in changed['sampleDims'] if dim['label'] == 'Length')['value'] = 60
            longer, _ = build(changed)
            # Strut length changes the number of punched back slots.
            if entry['id'] != 'strut-channel':
                self.assertAlmostEqual(longer.volume, original.volume * 1.5, delta=1e-5)
            self.assertAlmostEqual(longer.bounding_box().size.Z, 60, delta=1e-6)
        invalid = {
            'equal-angle':('Height', 21), 'square-hollow-section':('Height', 24),
            'oval-tube':('Wall thickness', 10), 'circular-hollow-section':('Inner diameter', 24),
            't-slot-extrusion-profile':('Root width', 4), 'v-slot-extrusion-profile':('Opening width', 4),
            'lipped-channel':('Lip width', 15), 'strut-channel':('Slot length', 22),
            'sigma-section':('Thickness', 10), 'corrugated-profile':('Pitch', 13),
            'hat-section':('Crown width', 40), 'h-section':('Flange thickness', 16),
        }
        for name, (label, value) in invalid.items():
            entry = copy.deepcopy(self.entries[name])
            next(dim for dim in entry['sampleDims'] if dim['label'] == label)['value'] = value
            with self.subTest(name=name), self.assertRaises(ValueError):
                build(entry)
