"""Cache identity binds source inputs and checks actual subset bytes."""
from pathlib import Path
import sys
import tempfile
import unittest
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'scripts'))
from font_subset_cache import cached_subset
from portable_fonts import subset_woff

class FontCacheTests(unittest.TestCase):
    def test_cache_preserves_verified_bytes_and_recovers_from_corruption(self):
        data=subset_woff('Inter-Regular.ttf','Cache')
        calls=[]
        def create():calls.append(1);return data
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory);inputs={'font':'source-hash','producer':'producer-hash','characters':'Cache'}
            self.assertEqual(cached_subset(root,inputs,create),data)
            before={p.name:(p.stat().st_mtime_ns,p.read_bytes()) for p in root.iterdir()}
            self.assertEqual(cached_subset(root,inputs,create),data)
            self.assertEqual(len(calls),1)
            self.assertEqual(before,{p.name:(p.stat().st_mtime_ns,p.read_bytes()) for p in root.iterdir()})
            next(root.glob('*.woff')).write_bytes(b'wOFFcorrupt')
            self.assertEqual(cached_subset(root,inputs,create),data)
            self.assertEqual(len(calls),2)
            cached_subset(root,{**inputs,'font':'changed-font'},create)
            self.assertEqual(len(calls),3)

    def test_non_woff_data_is_not_cached(self):
        with tempfile.TemporaryDirectory() as directory:
            with self.assertRaises(ValueError):cached_subset(Path(directory),{},lambda:b'invalid')
            self.assertEqual(list(Path(directory).iterdir()),[])

if __name__=='__main__':unittest.main()
