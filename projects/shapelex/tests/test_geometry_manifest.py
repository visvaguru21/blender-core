import json,sys,tempfile,unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'pipeline/geometry'))
from geometry_manifest import build_manifest
from artifact_identity import write_json_if_changed

class GeometryManifestTests(unittest.TestCase):
    def test_pending_cad_and_intentional_vectors_are_distinguished(self):
        entries=[{'id':'ready','family':'solid','variant':'cube'},
                 {'id':'pending','family':'solid','variant':'cube'},
                 {'id':'diagram','family':'curve','variant':'diagram'}]
        result=build_manifest(entries,[{'id':'ready'}],[],{'cube'})
        reasons={r['id']:r['reason'] for r in result['unsupportedEntries']}
        self.assertEqual(reasons['diagram'],'Intentional vector illustration')
        self.assertIn('pending or failed',reasons['pending'])
        self.assertEqual(result['supportedCount'],1)
        self.assertEqual(result['renderPendingCount'],1)

    def test_equivalent_batch_and_legacy_inputs_preserve_manifest_bytes_and_mtime(self):
        entries=[{'id':i,'family':'solid','variant':'cube'} for i in ('a','b')]
        records=[{'id':'b'},{'id':'a'}];renders=[{'id':'b','rendererKind':'blender'},{'id':'a','rendererKind':'cpu'}]
        first=build_manifest(entries,records,renders,{'cube'})
        second=build_manifest(entries,list(reversed(records)),list(reversed(renders)),{'cube'},first['renderSettings'])
        self.assertEqual(first,second)
        with tempfile.TemporaryDirectory() as directory:
            path=Path(directory)/'manifest.json';write_json_if_changed(path,first)
            before=(path.read_bytes(),path.stat().st_mtime_ns)
            self.assertFalse(write_json_if_changed(path,second))
            self.assertEqual(before,(path.read_bytes(),path.stat().st_mtime_ns))
