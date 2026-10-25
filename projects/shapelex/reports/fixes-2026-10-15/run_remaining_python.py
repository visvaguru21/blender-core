"""Execute all Python modules except the geometry suite already run separately."""
from pathlib import Path
import sys,unittest
root=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(root/'tests'))
suite=unittest.TestSuite()
for path in sorted((root/'tests').glob('test_*.py')):
 if path.name=='test_geometry_pipeline.py':continue
 suite.addTests(unittest.defaultTestLoader.loadTestsFromName(path.stem))
result=unittest.TextTestRunner(verbosity=2).run(suite)
raise SystemExit(0 if result.wasSuccessful() else 1)
