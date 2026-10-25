"""The geometry render command remains usable when Blender cannot launch."""
from __future__ import annotations

import contextlib
import io
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "pipeline" / "geometry"))
import render  # noqa: E402


class RendererFallbackTests(unittest.TestCase):
    def test_auto_uses_cpu_for_missing_renders_when_blender_is_unavailable(self):
        with patch.object(sys, "argv", ["render.py", "--renderer", "auto"]), \
             patch.object(render, "render_record_is_current", return_value=False), \
             patch.object(render.shutil, "which", return_value=None), \
             patch.object(render.subprocess, "run", return_value=type("R", (), {"returncode": 0})()) as run:
            self.assertEqual(render.main(), 0)
        run.assert_called_once()
        self.assertIn("--pending-only", run.call_args.args[0])

    def test_auto_fills_only_missing_models_after_blender_crashes(self):
        result = [type("R", (), {"returncode": code})() for code in (-11, 0)]
        errors = io.StringIO()
        with patch.object(sys, "argv", ["render.py", "--renderer", "auto"]), \
             patch.object(render, "render_record_is_current", return_value=False), \
             patch.object(render.shutil, "which", return_value="/mock/blender"), \
             patch.object(render.subprocess, "run", side_effect=result) as run, \
             contextlib.redirect_stderr(errors):
            self.assertEqual(render.main(), 0)
        self.assertEqual(run.call_count, 2)
        self.assertIn("--pending-only", run.call_args.args[0])
        self.assertIn("CPU renderer", errors.getvalue())


if __name__ == "__main__":
    unittest.main()
