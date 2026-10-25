"""Actual outline areas, unequal polygon sides and independent mesh exports."""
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
from polygon_regions import build_polygon_region

class PolygonRegionTests(unittest.TestCase):
    def test_exact_areas_and_exported_outlines(self):
        cases={
            'chamfered-rectangle':({'width':40,'height':32,'corner setback':4},1248),
            'greek-cross':({'overall span':40,'arm width':12},816),
            'latin-cross':({'height':40,'width':28,'arm width':8,'crossbar centre height':26},480),
            'chevron':({'width':40,'height':24,'horizontal inset':6},244.8),
            'arrow':({'length':40,'head length':16,'shaft width':8,'head width':24},384),
            'star-polygon':({'outer radius':20,'inner radius':9,'points':8},8*20*9*math.sin(math.pi/8)),
        }
        points=np.array([[0,0],[32,0],[40,9.6],[36,32],[16,25.6],[0,16]])
        area=abs(np.dot(points[:,0],np.roll(points[:,1],-1))-np.dot(points[:,1],np.roll(points[:,0],-1)))/2
        cases['irregular-polygon']=({'width':40,'height':32},area)
        with tempfile.TemporaryDirectory() as directory:
            for name,(p,area) in cases.items():
                with self.subTest(name=name):
                    solid,_=build_polygon_region({'variant':name},p)
                    self.assertAlmostEqual(solid.volume,area,delta=area*1e-7)
                    path=Path(directory)/(name+'.stl');export_stl(solid,path)
                    mesh=trimesh.load_mesh(path,force='mesh')
                    self.assertTrue(mesh.is_watertight,name)
                    self.assertTrue(mesh.is_winding_consistent,name)
                    self.assertAlmostEqual(mesh.volume,area,delta=area*1e-6)
                    np.testing.assert_allclose(mesh.bounds[:,2],[0,1],atol=1e-6)
                    if name=='irregular-polygon':
                        actual=np.array([(v.X,v.Y) for v in solid.vertices() if abs(v.Z)<1e-7])
                        self.assertEqual(len(actual),6)
                        for point in points:self.assertLess(np.linalg.norm(actual-point,axis=1).min(),1e-7)
                        lengths=np.linalg.norm(points-np.roll(points,-1,axis=0),axis=1)
                        self.assertGreater(len(set(np.round(lengths,5))),3)

    def test_invalid_shapes_are_rejected(self):
        for name,p in [('greek-cross',{'overall span':40,'arm width':40}),('latin-cross',{'height':40,'width':28,'arm width':8,'crossbar centre height':15}),('star-polygon',{'outer radius':20,'inner radius':20,'points':5})]:
            with self.assertRaises(ValueError):build_polygon_region({'variant':name},p)

if __name__=='__main__':unittest.main()
