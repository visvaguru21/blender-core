"""Unit and integration tests for Smart Remesh CLI and pipeline."""

import os
import sys
import json
import shutil
import tempfile
import subprocess
import unittest
import pytest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def test_cli_help():
    """The CLI must remain usable even when the optional extension is absent."""
    proc = subprocess.run(
        [sys.executable, str(ROOT / "scripts" / "remesh.py"), "--help"],
        capture_output=True,
        text=True,
    )
    assert proc.returncode == 0
    assert "organic" in proc.stdout
    assert "loopdrop" in proc.stdout
    assert "--check" in proc.stdout


def test_doctor_reports_smart_remesh_capability():
    """The doctor must report optional Smart Remesh state without requiring it."""
    proc = subprocess.run(
        [sys.executable, str(ROOT / "scripts" / "doctor.py")],
        capture_output=True,
        text=True,
    )
    assert proc.returncode == 0
    assert "Smart Remesh" in proc.stdout


@pytest.mark.blender
@pytest.mark.requires_smart_remesh
class SmartRemeshTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.blender = shutil.which("blender") or "/opt/homebrew/bin/blender" or "/Applications/Blender.app/Contents/MacOS/Blender"
        if not (cls.blender and os.path.isfile(cls.blender)):
            raise unittest.SkipTest("Blender not found")
        probe = subprocess.run(
            [sys.executable, str(ROOT / "scripts" / "remesh.py"), "--blender", cls.blender, "--check"],
            capture_output=True,
            text=True,
        )
        if probe.returncode != 0:
            reason = (probe.stdout or probe.stderr).strip().replace("\n", " ")
            raise unittest.SkipTest(f"Smart Remesh unavailable for {cls.blender}: {reason}")

    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.work_dir = Path(self.temp_dir.name)

    def tearDown(self):
        self.temp_dir.cleanup()

    def test_loopdrop_pipeline(self):
        """Test loopdrop mode on a cylinder STL."""
        import trimesh

        in_stl = self.work_dir / "test_cyl.stl"
        out_stl = self.work_dir / "test_cyl_dropped.stl"
        json_out = self.work_dir / "summary.json"

        # Create a test cylinder with redundant height loops
        subprocess.run(
            [
                self.blender,
                "--background",
                "--python-expr",
                f"import bpy\n"
                f"bpy.ops.wm.read_homefile(use_empty=True)\n"
                f"bpy.ops.mesh.primitive_cylinder_add(vertices=32, radius=10.0, depth=30.0)\n"
                f"bpy.ops.object.mode_set(mode='EDIT')\n"
                f"bpy.ops.mesh.subdivide(number_cuts=4)\n"
                f"bpy.ops.object.mode_set(mode='OBJECT')\n"
                f"bpy.ops.wm.stl_export(filepath=r'{str(in_stl)}')\n"
            ],
            check=True,
            capture_output=True
        )

        proc = subprocess.run(
            [
                sys.executable,
                str(ROOT / "scripts" / "remesh.py"),
                str(in_stl),
                "--out", str(out_stl),
                "--mode", "loopdrop",
                "--axis", "z",
                "--json", str(json_out),
            ],
            capture_output=True,
            text=True
        )
        self.assertEqual(proc.returncode, 0, f"Error: {proc.stderr}\nStdout: {proc.stdout}")
        self.assertTrue(out_stl.is_file(), "Output STL was not created")
        self.assertTrue(json_out.is_file(), "Summary JSON was not created")

        summary = json.loads(json_out.read_text())
        self.assertEqual(summary["mode"], "loopdrop")
        self.assertTrue(summary["after"]["is_watertight"])

        # Load exported mesh and verify validity
        loaded = trimesh.load(str(out_stl))
        self.assertGreater(len(loaded.faces), 0)
        self.assertAlmostEqual(loaded.extents[0], 20.0, delta=1.0)
        self.assertAlmostEqual(loaded.extents[1], 20.0, delta=1.0)
        self.assertAlmostEqual(loaded.extents[2], 30.0, delta=1.0)

    def test_organic_pipeline(self):
        """Test organic quad remesh pipeline on a test sphere/mesh."""
        import trimesh

        in_stl = self.work_dir / "test_sphere.stl"
        out_stl = self.work_dir / "test_sphere_quads.stl"
        json_out = self.work_dir / "organic_summary.json"

        sphere = trimesh.creation.icosphere(subdivisions=3, radius=15.0)
        sphere.export(str(in_stl))

        proc = subprocess.run(
            [
                sys.executable,
                str(ROOT / "scripts" / "remesh.py"),
                str(in_stl),
                "--out", str(out_stl),
                "--mode", "organic",
                "--faces", "400",
                "--json", str(json_out),
            ],
            capture_output=True,
            text=True
        )
        self.assertEqual(proc.returncode, 0, f"Error: {proc.stderr}\nStdout: {proc.stdout}")
        self.assertTrue(out_stl.is_file())

        summary = json.loads(json_out.read_text())
        self.assertEqual(summary["mode"], "organic")
        self.assertGreaterEqual(summary["after"]["quad_ratio"], 0.85)

        loaded = trimesh.load(str(out_stl))
        self.assertTrue(loaded.is_watertight)
        self.assertAlmostEqual(loaded.extents[0], 30.0, delta=1.5)


if __name__ == "__main__":
    unittest.main()
