"""Measure exact planar regions and independently reload their exports."""
import math
import json
from pathlib import Path
import sys
import tempfile
import unittest
import numpy as np
import trimesh
from build123d import export_stl

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT / 'pipeline/geometry'))
from additional_shapes import build_additional_shape,SHAPE_NAMES

SAMPLES = {
    'circle':({'radius':20},math.pi*400),
    'ellipse':({'major radius':20,'minor radius':12},math.pi*240),
    'semicircle':({'radius':20},math.pi*200),
    'quadrant':({'radius':20},math.pi*100),
    'equilateral-triangle':({'side':30},math.sqrt(3)*900/4),
    'isosceles-triangle':({'base':30,'height':28},420),
    'right-triangle':({'base':32,'height':24},384),
    'scalene-triangle':({'base':32,'height':21,'apex offset':11},336),
    'obtuse-triangle':({'base':26,'height':12,'overhang':8},156),
    'square':({'side':28},784),
    'rectangle':({'length':40,'width':24},960),
    'rhombus':({'horizontal diagonal':40,'vertical diagonal':24},480),
    'parallelogram':({'base':26,'height':24,'shear':8},624),
    'isosceles-trapezoid':({'bottom width':40,'top width':24,'height':24},768),
    'right-trapezoid':({'bottom width':40,'top width':24,'height':24},768),
    'kite':({'width':26,'upper height':18,'lower height':16},442),
}
for name,n in [('pentagon',5),('hexagon',6),('heptagon',7),('octagon',8),('decagon',10),('dodecagon',12)]:
    SAMPLES[name] = ({'circumradius':20},n*400*math.sin(2*math.pi/n)/2)


class AdditionalShapeTests(unittest.TestCase):
    def build(self,name,p):
        return build_additional_shape({'variant':'draft-'+name},{key:float(value) for key,value in p.items()})[0]

    def test_all_declared_regions_have_correct_area_and_closed_independent_exports(self):
        self.assertEqual(set(SAMPLES),SHAPE_NAMES)
        with tempfile.TemporaryDirectory() as directory:
            for name,(p,area) in SAMPLES.items():
                with self.subTest(name=name):
                    shape = self.build(name,p)
                    self.assertTrue(shape.is_valid)
                    self.assertEqual(len(shape.solids()),1)
                    self.assertAlmostEqual(shape.volume,area,delta=area*1e-6)
                    path = Path(directory)/f'{name}.stl'
                    export_stl(shape,path,tolerance=.01,angular_tolerance=.1)
                    mesh = trimesh.load_mesh(path,force='mesh')
                    self.assertTrue(mesh.is_watertight)
                    self.assertTrue(mesh.is_winding_consistent)
                    self.assertAlmostEqual(mesh.volume,area,delta=area*.003)
                    np.testing.assert_allclose(mesh.bounds[:,2],[0,1],atol=1e-6)

    def test_each_region_scales_area_quadratically_without_changing_display_thickness(self):
        for name,(p,area) in SAMPLES.items():
            for scale in (.6,1.2):
                shape = self.build(name,{key:value*scale for key,value in p.items()})
                self.assertAlmostEqual(shape.volume,area*scale**2,delta=area*1e-6)
                self.assertAlmostEqual(shape.bounding_box().size.Z,1,delta=1e-6)

    def test_triangle_names_match_measured_edges_and_angles(self):
        for name in ('equilateral-triangle','isosceles-triangle','right-triangle','scalene-triangle','obtuse-triangle'):
            shape = self.build(name,SAMPLES[name][0])
            points = np.asarray([(v.X,v.Y) for v in shape.vertices() if abs(v.Z)<1e-7])
            self.assertEqual(len(points),3,name)
            lengths = sorted(np.linalg.norm(points[(i+1)%3]-points[i]) for i in range(3))
            angles=[]
            for i in range(3):
                a,b = points[(i+1)%3]-points[i],points[(i+2)%3]-points[i]
                angles.append(math.degrees(math.acos(float(np.dot(a,b)/np.linalg.norm(a)/np.linalg.norm(b)))))
            if name=='equilateral-triangle':np.testing.assert_allclose(lengths,[30]*3,atol=1e-7)
            if name=='isosceles-triangle':self.assertAlmostEqual(lengths[1],lengths[2],delta=1e-7)
            if name=='right-triangle':self.assertLess(min(abs(angle-90) for angle in angles),1e-6)
            if name=='scalene-triangle':self.assertGreater(min(lengths[1]-lengths[0],lengths[2]-lengths[1]),1)
            if name=='obtuse-triangle':self.assertGreater(max(angles),90)

    def test_invalid_and_name_ambiguous_profiles_are_rejected(self):
        for name,p in [('circle',{'radius':0}),('ellipse',{'major radius':12,'minor radius':20}),
                       ('rhombus',{'horizontal diagonal':20,'vertical diagonal':20}),
                       ('scalene-triangle',{'base':32,'height':21,'apex offset':16}),
                       ('right-trapezoid',{'bottom width':24,'top width':40,'height':24})]:
            with self.subTest(name=name),self.assertRaises(ValueError):self.build(name,p)

    def test_catalogue_models_preserve_measured_regions_and_shared_flat_framing(self):
        manifest = json.loads((ROOT / 'pipeline/output/geometry/manifest.json').read_text())
        records = {record['id']:record for record in manifest['entries']}
        scales=[]
        for name,(_,area) in SAMPLES.items():
            record = records[name]
            self.assertEqual(record['category'],'shape-2d')
            self.assertAlmostEqual(record['brepVolumeMm3'],area,delta=area*1e-6,msg=name)
            mesh = trimesh.load_mesh(ROOT / 'pipeline/output/geometry' / name / 'final.stl',force='mesh')
            self.assertTrue(mesh.is_watertight,name)
            self.assertAlmostEqual(mesh.volume,area,delta=area*.003,msg=name)
            anchors = json.loads((ROOT / 'pipeline/output/geometry' / name / 'render/anchors.json').read_text())
            self.assertEqual(anchors['camera']['direction'],[0,0,1],name)
            self.assertEqual(set(anchors['projectedBoundingDimensions']),{'x','y'},name)
            scales.append(anchors['camera']['orthoScaleMm'])
        np.testing.assert_allclose(scales,[40*4/3*1.15]*len(scales),atol=1e-7)
