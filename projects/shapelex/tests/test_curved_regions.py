"""Independent arc-region areas, solid exports and constant-width proof."""
import math
from pathlib import Path
import sys
import tempfile
import unittest
import numpy as np
import trimesh
from build123d import export_stl
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'pipeline/geometry'))
from curved_regions import build_curved_region

class CurvedRegionTests(unittest.TestCase):
    def test_exact_region_areas_and_reloaded_meshes(self):
        r,d=20,20
        overlap=2*r*r*math.acos(d/(2*r))-.5*d*math.sqrt(4*r*r-d*d)
        cases={
            'd-shape':({'radius':20,'flat distance from centre':6},400*math.pi-(400*math.acos(.3)-6*math.sqrt(400-36))),
            'double-d':({'radius':20,'flat distance from centre':12},400*math.pi-2*(400*math.acos(.6)-12*16)),
            'tombstone-shape':({'width':24,'straight height':20},480+72*math.pi),
            'sector':({'radius':20,'angle':60},math.pi*400/6),
            'circular-segment':({'radius':20,'angle':60},200*(math.pi/3-math.sin(math.pi/3))),
            'annular-sector':({'outer radius':20,'inner radius':12,'angle':120},math.pi*(400-144)/3),
            'crescent':({'radius':r,'centre separation':d},math.pi*r*r-overlap),
            'vesica-piscis':({'radius':r,'centre separation':d},overlap),
            'reuleaux-triangle':({'constant width':40},(math.pi-math.sqrt(3))*800),
        }
        with tempfile.TemporaryDirectory() as directory:
            for name,(parameters,area) in cases.items():
                with self.subTest(name=name):
                    shape,_=build_curved_region({'variant':name},parameters)
                    self.assertAlmostEqual(shape.volume,area,delta=area*1e-7)
                    path=Path(directory)/(name+'.stl')
                    export_stl(shape,path,tolerance=.002,angular_tolerance=.04)
                    mesh=trimesh.load_mesh(path,force='mesh')
                    self.assertTrue(mesh.is_watertight)
                    self.assertTrue(mesh.is_winding_consistent)
                    self.assertAlmostEqual(mesh.volume,area,delta=area*.003)
                    np.testing.assert_allclose(mesh.bounds[:,2],[0,1],atol=1e-6)
                    if name=='reuleaux-triangle':
                        vertices=mesh.vertices[:,:2]
                        for angle in np.linspace(0,math.pi,73):
                            projected=vertices@np.array([math.cos(angle),math.sin(angle)])
                            self.assertAlmostEqual(np.ptp(projected),40,delta=.006)

    def test_degenerate_regions_are_rejected(self):
        for name,p in [('sector',{'radius':20,'angle':360}),('annular-sector',{'outer radius':20,'inner radius':20,'angle':90}),('vesica-piscis',{'radius':20,'centre separation':40})]:
            with self.assertRaises(ValueError):build_curved_region({'variant':name},p)

if __name__=='__main__':unittest.main()
