"""Deburring removes the specified triangular edge break from the actual stock."""
import copy,math,sys,tempfile,unittest
from pathlib import Path
import trimesh,yaml
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'pipeline/geometry'))
from generate import build,measure_and_export

class DeburrTests(unittest.TestCase):
    def test_authored_edge_break_changes_actual_removed_volume(self):
        source=next(e for e in yaml.safe_load((ROOT/'content/entries.yaml').read_text()) if e['id']=='deburr')
        for size in (1.2,1.8):
            entry=copy.deepcopy(source)
            next(d for d in entry['sampleDims'] if d['label']=='Edge break size')['value']=size
            with self.subTest(edge_break=size),tempfile.TemporaryDirectory() as directory:
                record=measure_and_export(entry,Path(directory))
                mesh=trimesh.load_mesh(Path(directory)/'final.stl',force='mesh')
                # A 45-degree break along the 40 mm edge removes a triangular prism.
                expected=60*40*12-40*size**2/2
                self.assertAlmostEqual(record['parameters']['edge break size'],size)
                self.assertAlmostEqual(record['brepVolumeMm3'],expected,delta=1e-5)
                self.assertAlmostEqual(mesh.volume,expected,delta=.02)
                self.assertTrue(mesh.is_watertight and mesh.is_winding_consistent)
                # The exposed diagonal edge must span the requested X/Z setback.
                diagonal=[edge for edge in mesh.vertices if abs(edge[0]-(30-size))<1e-5 and abs(edge[2]-12)<1e-5]
                self.assertTrue(diagonal,'missing chamfer setback at the top surface')

    def test_edge_break_cannot_consume_the_stock(self):
        entry=next(e for e in yaml.safe_load((ROOT/'content/entries.yaml').read_text()) if e['id']=='deburr')
        next(d for d in entry['sampleDims'] if d['label']=='Edge break size')['value']=12
        with self.assertRaisesRegex(ValueError,'edge break must leave'):
            build(entry)
