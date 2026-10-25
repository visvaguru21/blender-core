"""Independent axial pitch, handedness and volume checks on real threads."""
from pathlib import Path
import math
import sys
import tempfile
import unittest
import json
import numpy as np
import trimesh
import yaml
from build123d import Vector, export_stl

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT / 'pipeline/geometry'))
from helical_threads import FASTENER_DRIVE_VARIANTS, FASTENER_HEAD_VARIANTS, FASTENER_NUT_VARIANTS, FASTENER_WASHER_VARIANTS, thread_profile, thread_solid, tapped_coupon
from generate import build as build_entry


class HelicalThreadTests(unittest.TestCase):
    def test_reloaded_thread_has_real_periodic_crests_roots_and_correct_handedness(self):
        major,pitch,depth,height = 10,2,1,8
        for left,height in ((False,8),(False,12),(False,16),(True,12)):
            solid = thread_solid(major,pitch,depth,height,left)
            self.assertTrue(solid.is_valid)
            # Axial flank length follows the specified 60 degree included angle.
            flank = depth/math.sqrt(3)
            crest = pitch/8
            root = pitch-crest-2*flank
            expected_area = math.pi/pitch*(root*4**2+crest*5**2+2*flank*(4**2+4*5+5**2)/3)
            self.assertAlmostEqual(solid.volume,expected_area*height,delta=expected_area*height*.0001)
            with tempfile.TemporaryDirectory() as directory:
                path = Path(directory)/'actual.stl'
                export_stl(solid,path,tolerance=.002,angular_tolerance=.08)
                mesh = trimesh.load_mesh(path,force='mesh')
                self.assertTrue(mesh.is_watertight)
                self.assertTrue(mesh.is_winding_consistent)
                self.assertLess(abs(mesh.volume-expected_area*height),expected_area*height*.003)
                probes, expected = [], []
                for turn in (1,2,3):
                    for phase,material in ((.1,False),(.65,True),(.9,False)):
                        angle = math.radians(13)
                        theta = 13/360
                        z = pitch*(turn+(phase-theta if left else 1-phase+theta))
                        # Avoid the underlying periodic face seam at Y=0.
                        point = (4.9*math.cos(angle),4.9*math.sin(angle),z)
                        self.assertEqual(solid.is_inside(Vector(point)),material,(left,point))
                        probes.append(point); expected.append(material)
                np.testing.assert_array_equal(mesh.contains(probes),expected)

    def test_tapped_holes_preserve_blind_floor_and_cut_actual_helical_walls(self):
        p = {'plate width':40,'plate height':30,'plate thickness':12,
             'major diameter':10,'pitch':2,'radial thread depth':1,'hole depth':8}
        for blind in (False,True):
            solid = tapped_coupon(p,blind)
            self.assertTrue(solid.is_valid)
            self.assertEqual(len(solid.solids()),1)
            self.assertEqual(solid.is_inside(Vector(0,0,2)),blind)
            self.assertFalse(solid.is_inside(Vector(0,0,10)))
            # At a constant radius the surface alternates once per full pitch.
            floor = 4 if blind else 0
            for z,material in ((floor+2.7,False),(floor+3.8,True),(floor+4.7,False),(floor+5.8,True)):
                self.assertEqual(solid.is_inside(Vector(4.9,0,z)),material,(blind,z))

    def test_impossible_profiles_and_lost_blind_floor_are_rejected(self):
        for args in ((6,0,.5,4),(6,1,3,4),(6,1,1,4),(6,1,.5,-1)):
            with self.assertRaises(ValueError): thread_solid(*args)
        with self.assertRaises(ValueError):
            tapped_coupon({'plate width':40,'plate height':30,'plate thickness':12,
                           'major diameter':10,'pitch':2,'radial thread depth':1,'hole depth':12},True)

    def test_supported_thread_profiles_have_distinct_valid_sections(self):
        kinds = ('metric','unified','pipe','acme','trapezoid','square','buttress','round')
        sections = {kind:thread_profile(12,3,.5,profile_kind=kind) for kind in kinds}
        self.assertTrue(all(face.is_valid and face.area > 0 for face in sections.values()))
        self.assertAlmostEqual(sections['metric'].area,sections['unified'].area,places=5)
        self.assertEqual(len({round(face.area,5) for face in sections.values()}),len(kinds)-1)

    def test_reusable_fastener_head_generator_builds_dimension_bound_profiles(self):
        names=('low-head-cap-screw','pan-head-screw','oval-head-screw','cheese-head-screw',
               'truss-head-screw','flange-head-screw','round-head-screw','carriage-bolt')
        entries={entry['id']:entry for entry in yaml.safe_load((ROOT/'content/entries.yaml').read_text())}
        volumes=[]
        for name in names:
            with self.subTest(name=name):
                entry=entries[name]
                self.assertIn(entry['variant'],FASTENER_HEAD_VARIANTS)
                shape,parameters=build_entry(entry)
                self.assertTrue(shape.is_valid)
                self.assertEqual(len(shape.solids()),1)
                self.assertGreater(shape.volume,0)
                head_width=parameters.get('flange diameter',parameters['head diameter'])
                self.assertAlmostEqual(shape.bounding_box().max.X-shape.bounding_box().min.X,
                                       head_width,delta=.01)
                self.assertGreater(shape.bounding_box().max.Z,0)
                volumes.append(round(shape.volume,3))
        self.assertEqual(len(set(volumes)),len(names))

        invalid=dict(entries['pan-head-screw'])
        invalid['sampleDims']=[dict(dimension) for dimension in invalid['sampleDims']]
        next(d for d in invalid['sampleDims'] if d['label']=='Head diameter')['value']=6
        with self.assertRaisesRegex(ValueError,'head diameter'):
            build_entry(invalid)

    def test_actual_catalogue_exports_include_the_named_helical_feature(self):
        manifest = json.loads((ROOT / 'pipeline/output/geometry/manifest.json').read_text())
        records = {record['id']:record for record in manifest['entries']}
        flank = 1/math.sqrt(3)
        area = math.pi/2*((2-.25-2*flank)*16+.25*25+2*flank*(16+20+25)/3)
        for name in ('external-thread','internal-thread','left-hand-thread','threaded-rod','tapped-hole','blind-tapped-hole'):
            record = records[name]
            self.assertEqual(record['parameters']['pitch'],2,name)
            self.assertEqual(record['parameters']['major diameter'],10,name)
            self.assertEqual(record['parameters']['radial thread depth'],1,name)
            if name in {'tapped-hole','blind-tapped-hole'}:
                cut = area*(8 if name=='blind-tapped-hole' else 12)
                expected_volume = 40*30*12-cut
            elif name=='internal-thread':
                cut = area*12
                expected_volume = math.pi*11**2*12-cut
            else:
                cut = area*12
                expected_volume = cut
            self.assertAlmostEqual(record['brepVolumeMm3'],expected_volume,delta=cut*.0001,msg=name)
            mesh = trimesh.load_mesh(ROOT / 'pipeline/output/geometry' / name / 'final.stl',force='mesh')
            self.assertTrue(mesh.is_watertight,name)
            self.assertTrue(mesh.is_winding_consistent,name)
            self.assertLess(abs(mesh.volume-expected_volume),cut*.003,name)
            material_is_thread = name not in {'tapped-hole','blind-tapped-hole','internal-thread'}
            probes, expected = [], []
            for turn in (2,3,4):
                for phase,crest in ((.1,False),(.65,True)):
                    left = name=='left-hand-thread'
                    z = 2*(turn+(phase-13/360 if left else 1-phase+13/360))
                    probes.append((4.9*math.cos(math.radians(13)),4.9*math.sin(math.radians(13)),z))
                    expected.append(crest if material_is_thread else not crest)
            np.testing.assert_array_equal(mesh.contains(probes),expected,err_msg=name)
            anchors = json.loads((ROOT / 'pipeline/output/geometry' / name / 'render/anchors.json').read_text())
            self.assertEqual(anchors['sectionView']['sourceStlSha256'],record['stlSha256'],name)

    def test_new_thread_profiles_are_measured_and_exported_as_closed_solids(self):
        names = ('metric-thread','fine-pitch-thread','unified-thread','acme-thread',
                 'trapezoidal-thread','square-thread','buttress-thread',
                 'tapered-pipe-thread','parallel-pipe-thread','round-thread',
                 'multi-start-thread','thread-runout','thread-chamfer')
        manifest = json.loads((ROOT / 'pipeline/output/geometry/manifest.json').read_text())
        records = {record['id']:record for record in manifest['entries']}
        for name in names:
            with self.subTest(name=name):
                record = records[name]
                self.assertGreater(record['brepVolumeMm3'],0)
                self.assertIn(record['parameters']['profile kind'],
                              {'metric','unified','acme','trapezoid','square','buttress','pipe','round','v'})
                mesh = trimesh.load_mesh(ROOT / 'pipeline/output/geometry' / name / 'final.stl',force='mesh')
                self.assertTrue(mesh.is_watertight)
                self.assertTrue(mesh.is_winding_consistent)
                self.assertGreater(mesh.volume,0)
                self.assertLess(abs(mesh.volume-record['brepVolumeMm3']),record['brepVolumeMm3']*.003)
                def outer_radius(z):
                    section=mesh.section(plane_origin=(0,0,z),plane_normal=(0,0,1))
                    radii=np.linalg.norm(section.vertices[:,:2],axis=1)
                    return float(radii.max())
                if name=='tapered-pipe-thread':
                    taper=outer_radius(1)-outer_radius(17)
                    self.assertGreater(taper,.1)
                    self.assertLess(taper,.3)
                elif name=='thread-runout':
                    self.assertLess(outer_radius(1.5),5.7)
                    self.assertGreater(outer_radius(9),5.9)
                    self.assertLess(outer_radius(16.5),5.7)
                elif name=='thread-chamfer':
                    self.assertLess(outer_radius(.1),5.7)
                    self.assertGreater(outer_radius(1.9),5.9)
        self.assertEqual(records['multi-start-thread']['parameters']['starts'],2)
        self.assertGreater(records['thread-runout']['brepVolumeMm3'],1000)
        self.assertGreater(records['thread-chamfer']['brepVolumeMm3'],1000)

    def test_fastener_head_catalogue_exports_match_their_dimension_records(self):
        names=('low-head-cap-screw','pan-head-screw','oval-head-screw','cheese-head-screw',
               'truss-head-screw','flange-head-screw','round-head-screw','carriage-bolt')
        manifest=json.loads((ROOT/'pipeline/output/geometry/manifest.json').read_text())
        records={record['id']:record for record in manifest['entries']}
        entries={entry['id']:entry for entry in yaml.safe_load((ROOT/'content/entries.yaml').read_text())}
        for name in names:
            with self.subTest(name=name):
                record=records[name]
                sample=entries[name]['sampleDims']
                self.assertIn('head profile',record['parameters'])
                self.assertEqual(record['parameters']['head diameter'],
                                 next(d['value'] for d in sample if d['label']=='Head diameter'))
                mesh=trimesh.load_mesh(ROOT/'pipeline/output/geometry'/name/'final.stl',force='mesh')
                self.assertTrue(mesh.is_watertight,name)
                self.assertTrue(mesh.is_winding_consistent,name)
                self.assertLess(abs(mesh.volume-record['brepVolumeMm3']),record['brepVolumeMm3']*.003,name)

    def test_fastener_drive_recesses_are_distinct_dimensioned_single_solids(self):
        names=('slotted-drive','phillips-drive','pozidriv-drive','hex-socket-drive',
               'hexalobular-drive','tamper-resistant-hexalobular','square-drive','spanner-drive')
        entries={entry['id']:entry for entry in yaml.safe_load((ROOT/'content/entries.yaml').read_text())}
        volumes=[]
        for name in names:
            with self.subTest(name=name):
                entry=entries[name]
                self.assertIn(entry['variant'],FASTENER_DRIVE_VARIANTS)
                solid,parameters=build_entry(entry)
                self.assertTrue(solid.is_valid)
                self.assertEqual(len(solid.solids()),1)
                self.assertAlmostEqual(solid.bounding_box().size.X,parameters['head diameter'],places=5)
                self.assertAlmostEqual(solid.bounding_box().size.Y,parameters['head diameter'],places=5)
                self.assertAlmostEqual(solid.bounding_box().size.Z,parameters['head height'],places=5)
                self.assertEqual(parameters['drive profile'],name)
                volumes.append(round(solid.volume,3))
                probe=(1.5,0,3) if name=='tamper-resistant-hexalobular' else (0,0,3)
                if name=='spanner-drive':
                    probe=(-2.5,0,3)
                self.assertFalse(solid.is_inside(Vector(probe)),(name,probe))
                if name=='tamper-resistant-hexalobular':
                    self.assertTrue(solid.is_inside(Vector((0,0,3))))
        self.assertEqual(len(set(volumes)),len(names))

    def test_fastener_drive_catalogue_exports_have_measured_cavities(self):
        names=('slotted-drive','phillips-drive','pozidriv-drive','hex-socket-drive',
               'hexalobular-drive','tamper-resistant-hexalobular','square-drive','spanner-drive')
        manifest=json.loads((ROOT/'pipeline/output/geometry/manifest.json').read_text())
        records={record['id']:record for record in manifest['entries']}
        entries={entry['id']:entry for entry in yaml.safe_load((ROOT/'content/entries.yaml').read_text())}
        for name in names:
            with self.subTest(name=name):
                record=records[name]
                sample=entries[name]['sampleDims']
                self.assertEqual(record['parameters']['drive profile'],name)
                self.assertEqual(record['parameters']['head diameter'],next(d['value'] for d in sample if d['label']=='Head diameter'))
                self.assertEqual(record['parameters']['head height'],4)
                self.assertEqual(record['parameters']['recess depth'],
                                 next(d['value'] for d in sample if d['label']=='Recess depth'))
                mesh=trimesh.load_mesh(ROOT/'pipeline/output/geometry'/name/'final.stl',force='mesh')
                self.assertTrue(mesh.is_watertight,name)
                self.assertTrue(mesh.is_winding_consistent,name)
                self.assertLess(abs(mesh.volume-record['brepVolumeMm3']),record['brepVolumeMm3']*.003,name)

    def test_washer_profiles_are_distinct_dimensioned_single_solids(self):
        names=('split-lock-washer','tooth-lock-washer','belleville-washer','wave-washer','shoulder-washer')
        entries={entry['id']:entry for entry in yaml.safe_load((ROOT/'content/entries.yaml').read_text())}
        volumes=[]
        for name in names:
            with self.subTest(name=name):
                entry=entries[name]
                self.assertIn(entry['variant'],FASTENER_WASHER_VARIANTS)
                solid,parameters=build_entry(entry)
                self.assertTrue(solid.is_valid)
                self.assertEqual(len(solid.solids()),1)
                if name != 'split-lock-washer':
                    self.assertAlmostEqual(solid.bounding_box().size.X,18,delta=.03)
                else:
                    self.assertGreater(solid.bounding_box().size.X,17.5)
                    self.assertLess(solid.bounding_box().size.X,18)
                self.assertAlmostEqual(solid.bounding_box().size.Y,18,delta=.03)
                self.assertEqual(parameters['washer profile'],name)
                volumes.append(round(solid.volume,3))
                self.assertTrue(solid.is_inside(Vector((0,0,.5))) is False)
        self.assertEqual(len(set(volumes)),len(names))
        split,_=build_entry(entries['split-lock-washer'])
        self.assertFalse(split.is_inside(Vector((8,0,.75))))
        self.assertTrue(split.is_inside(Vector((-8,0,1.5))))
        toothed,_=build_entry(entries['tooth-lock-washer'])
        self.assertTrue(toothed.is_inside(Vector((8.7,0,.75))))
        self.assertFalse(toothed.is_inside(Vector((8.7*math.cos(math.pi/12),8.7*math.sin(math.pi/12),.75))))
        belleville,_=build_entry(entries['belleville-washer'])
        self.assertTrue(belleville.is_inside(Vector((8.5,0,.5))))
        self.assertFalse(belleville.is_inside(Vector((8,0,1.4))))
        wave,_=build_entry(entries['wave-washer'])
        self.assertAlmostEqual(wave.bounding_box().size.Z,2.1,delta=.01)
        shoulder,_=build_entry(entries['shoulder-washer'])
        self.assertAlmostEqual(shoulder.bounding_box().size.Z,8,places=5)

    def test_washer_catalogue_exports_have_closed_measured_profiles(self):
        names=('split-lock-washer','tooth-lock-washer','belleville-washer','wave-washer','shoulder-washer')
        manifest=json.loads((ROOT/'pipeline/output/geometry/manifest.json').read_text())
        records={record['id']:record for record in manifest['entries']}
        for name in names:
            with self.subTest(name=name):
                record=records[name]
                self.assertEqual(record['parameters']['washer profile'],name)
                mesh=trimesh.load_mesh(ROOT/'pipeline/output/geometry'/name/'final.stl',force='mesh')
                self.assertTrue(mesh.is_watertight,name)
                self.assertTrue(mesh.is_winding_consistent,name)
                self.assertLess(abs(mesh.volume-record['brepVolumeMm3']),record['brepVolumeMm3']*.003,name)

    def test_specialty_nut_profiles_are_distinct_and_fit_their_dimensions(self):
        names=('jam-nut','coupling-nut','cap-nut','wing-nut','castle-nut','t-nut')
        entries={entry['id']:entry for entry in yaml.safe_load((ROOT/'content/entries.yaml').read_text())}
        shapes={}; volumes=[]
        for name in names:
            with self.subTest(name=name):
                entry=entries[name]
                self.assertIn(entry['variant'],FASTENER_NUT_VARIANTS)
                solid,parameters=build_entry(entry)
                self.assertTrue(solid.is_valid)
                self.assertEqual(len(solid.solids()),1)
                self.assertEqual(parameters['nut profile'],name)
                self.assertTrue(parameters['bore is illustrative and unthreaded'])
                self.assertFalse(solid.is_inside(Vector((0,0,1))))
                shapes[name]=solid
                volumes.append(round(solid.volume,3))
        self.assertEqual(len(set(volumes)),len(names))
        self.assertAlmostEqual(shapes['jam-nut'].bounding_box().size.Z,2.5,places=5)
        self.assertAlmostEqual(shapes['coupling-nut'].bounding_box().size.Z,12,places=5)
        self.assertAlmostEqual(shapes['wing-nut'].bounding_box().size.X,22,places=5)
        self.assertTrue(shapes['wing-nut'].is_inside(Vector((10,0,2))))
        self.assertAlmostEqual(shapes['t-nut'].bounding_box().size.Z,11,places=5)
        self.assertTrue(shapes['t-nut'].is_inside(Vector((7,0,-.75))))
        self.assertFalse(shapes['castle-nut'].is_inside(Vector((5.3,0,5))))
        self.assertTrue(shapes['castle-nut'].is_inside(Vector((4.2,2.7,5))))
        self.assertFalse(shapes['cap-nut'].is_inside(Vector((0,0,2))))
        self.assertTrue(shapes['cap-nut'].is_inside(Vector((0,0,6.7))))

    def test_specialty_nut_catalogue_exports_match_closed_measured_bores(self):
        names=('jam-nut','coupling-nut','cap-nut','wing-nut','castle-nut','t-nut')
        manifest=json.loads((ROOT/'pipeline/output/geometry/manifest.json').read_text())
        records={record['id']:record for record in manifest['entries']}
        for name in names:
            with self.subTest(name=name):
                record=records[name]
                self.assertEqual(record['parameters']['nut profile'],name)
                self.assertTrue(record['parameters']['bore is illustrative and unthreaded'])
                mesh=trimesh.load_mesh(ROOT/'pipeline/output/geometry'/name/'final.stl',force='mesh')
                self.assertTrue(mesh.is_watertight,name)
                self.assertTrue(mesh.is_winding_consistent,name)
                self.assertLess(abs(mesh.volume-record['brepVolumeMm3']),record['brepVolumeMm3']*.003,name)
