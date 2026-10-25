"""Independent checks for the exact plan reference examples before integration."""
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
from example_fixtures import reference_bezel,reference_counterbore,reference_fillet

class ExampleFixtureTests(unittest.TestCase):
    def test_reference_dimensions_volumes_and_exported_features(self):
        k=4-math.pi
        stock=(4000-k*9)*16
        inner=2100-k*4
        outer=2496-k*16
        cases=[('bezel',reference_bezel(),(80,50,17.5),stock-inner+(outer-inner)*1.5),
               ('counterbore',reference_counterbore(),(60,40,12),28800-math.pi*3.3**2*12-math.pi*(5.5**2-3.3**2)*6.5),
               ('fillet',reference_fillet(),(60,40,20),(2400-k*36)*20)]
        with tempfile.TemporaryDirectory() as directory:
            for name,shape,extents,volume in cases:
                self.assertTrue(shape.is_valid,name)
                self.assertAlmostEqual(shape.volume,volume,delta=volume*1e-7,msg=name)
                path=Path(directory)/(name+'.stl');export_stl(shape,path,tolerance=.002,angular_tolerance=.04)
                mesh=trimesh.load_mesh(path,force='mesh')
                self.assertTrue(mesh.is_watertight,name)
                np.testing.assert_allclose(mesh.extents,extents,atol=.003)
                self.assertAlmostEqual(mesh.volume,volume,delta=volume*.003,msg=name)
                if name=='bezel':
                    np.testing.assert_array_equal(mesh.contains([[0,0,6.9],[0,0,7.1],[31,0,9],[33,0,9]]),[True,False,True,False])
                if name=='counterbore':
                    np.testing.assert_array_equal(mesh.contains([[4,0,-.6],[4,0,-.4],[0,0,-5],[6,0,5]]),[True,False,False,True])

if __name__=='__main__':unittest.main()
