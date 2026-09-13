"""Headless Blender integration test verifying evaluated geometry audit and triple evidence rendering."""

import json
import os
from pathlib import Path
import subprocess
import tempfile
import unittest

import numpy as np

from blender_core.lithophane import (
    ButtressSpec,
    LithophaneSpec,
    MountType,
    ShapeType,
    export_binary_stl,
    generate_curved_arc_mesh,
)

ROOT = Path(__file__).resolve().parents[1]
BLENDER_BIN = os.environ.get("BLENDER_BIN", "/opt/homebrew/bin/blender")


class TestLithophaneBlender(unittest.TestCase):
    def setUp(self):
        self.tmp_dir = tempfile.TemporaryDirectory()
        self.tmp_path = Path(self.tmp_dir.name)

    def tearDown(self):
        self.tmp_dir.cleanup()

    @unittest.skipUnless(os.path.exists(BLENDER_BIN), f"Blender binary not found at {BLENDER_BIN}")
    def test_blender_evaluated_audit_and_evidence_render(self):
        # 1. Generate a curved arc lithophane mesh
        grid = np.linspace(1.0, 2.5, 400).reshape(20, 20).astype(np.float32)
        spec = LithophaneSpec(
            shape=ShapeType.CURVED_ARC,
            width_mm=60.0,
            height_mm=45.0,
            radius_mm=40.0,
            arc_angle_deg=100.0,
            min_thickness_mm=0.8,
            max_thickness_mm=2.5,
            mount_type=MountType.FRAME_BORDER,
            buttress=ButtressSpec(enabled=False),
            add_mouse_ears=False,
        )
        verts, faces = generate_curved_arc_mesh(grid, spec)

        # Export binary STL
        stl_path = self.tmp_path / "test_arc.stl"
        export_binary_stl(verts, faces, stl_path)
        self.assertTrue(stl_path.is_file())

        npz_path = self.tmp_path / "mesh_data.npz"
        np.savez_compressed(npz_path, verts=verts, faces=faces)

        spec_json_path = self.tmp_path / "spec.json"
        spec_json_path.write_text(json.dumps(spec.to_dict()))

        # 2. Write headless Blender runner script
        runner_script = self.tmp_path / "run_test_blender.py"
        script_code = f"""
import sys
import json
from pathlib import Path
import numpy as np

sys.path.insert(0, {repr(str(ROOT))})
sys.path.insert(0, {repr(str(ROOT / "src"))})

from blender_core.lithophane import (
    LithophaneSpec,
    build_lithophane_in_blender,
    setup_dual_lighting_and_render_evidence,
    audit_lithophane_evaluated_geometry,
)

spec_data = json.loads(Path({repr(str(spec_json_path))}).read_text())
spec = LithophaneSpec.from_dict(spec_data)

mesh_data = np.load({repr(str(npz_path))})
v = mesh_data["verts"]
f = mesh_data["faces"]

obj = build_lithophane_in_blender(v, f, spec)
evidence = setup_dual_lighting_and_render_evidence(obj, spec, Path({repr(str(self.tmp_path))}))
report = audit_lithophane_evaluated_geometry(obj)

report_file = Path({repr(str(self.tmp_path))}) / "geometry_audit.json"
report_file.write_text(json.dumps(report, indent=2))
print("AUDIT_RESULT:" + json.dumps(report))
"""
        runner_script.write_text(script_code)

        # 3. Execute in headless Blender
        cmd = [
            BLENDER_BIN,
            "--background",
            "--python-exit-code", "1",
            "--python", str(runner_script),
        ]
        res = subprocess.run(cmd, capture_output=True, text=True, timeout=60)
        self.assertEqual(res.returncode, 0, f"Blender execution failed:\nSTDOUT:\n{res.stdout}\nSTDERR:\n{res.stderr}")

        # 4. Verify Evaluated Geometry Audit JSON
        audit_file = self.tmp_path / "geometry_audit.json"
        self.assertTrue(audit_file.is_file(), "geometry_audit.json must be generated")

        audit = json.loads(audit_file.read_text())
        self.assertEqual(audit["status"], "PASS", f"Geometry audit failed: {audit}")
        self.assertEqual(audit["non_manifold_edges"], 0)
        self.assertEqual(audit["boundary_edges"], 0)
        self.assertEqual(audit["degenerate_faces"], 0)
        self.assertGreater(audit["signed_volume_mm3"], 0)

        # 5. Verify Triple Evidence Renders
        for name in ["evidence_relief.png", "evidence_backlit.png", "evidence_heatmap.png"]:
            img_path = self.tmp_path / name
            self.assertTrue(img_path.is_file(), f"Evidence render '{name}' missing")
            self.assertGreater(img_path.stat().st_size, 5000, f"Evidence render '{name}' is too small/empty")


if __name__ == "__main__":
    unittest.main()
