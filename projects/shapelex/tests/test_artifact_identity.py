"""Changed inputs and modified files must never reuse old geometry evidence."""
from __future__ import annotations

import contextlib
import copy
import io
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "pipeline" / "geometry"))
import generate
import render
import artifact_identity
from artifact_identity import file_sha256, geometry_record_is_current, geometry_source_sha256, render_record_is_current, stamp_render_record


class ArtifactIdentityTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.cube = next(entry for entry in yaml.safe_load((ROOT / "content/entries.yaml").read_text()) if entry["id"] == "cube")

    def render_fixture(self, directory):
        root = Path(directory) / "cube"
        (root / "render").mkdir(parents=True)
        (root / "final.stl").write_bytes(b"measured mesh fixture")
        geometry = {"id": "cube", "stlSha256": file_sha256(root / "final.stl"), "brepBoundsMm": [[-20]*3, [20]*3]}
        record = {"id": "cube"}
        for key, name in {"image": "beauty.png", "mask": "mask.png", "depth": "depth.png", "lineart": "lineart.png"}.items():
            record[key] = "render/" + name
            (root / record[key]).write_bytes(b"render pass fixture")
        record["anchors"] = "render/anchors.json"
        (root / record["anchors"]).write_text(json.dumps({"sourceStlSha256": geometry["stlSha256"], "meshBoundsMm": geometry["brepBoundsMm"]}))
        return root, geometry, stamp_render_record(record, geometry, root, "cpu")

    def test_same_outer_bounds_cannot_hide_a_changed_mesh(self):
        with tempfile.TemporaryDirectory() as directory:
            root, geometry, record = self.render_fixture(directory)
            self.assertTrue(render_record_is_current(record, geometry, root))
            (root / "final.stl").write_bytes(b"different interior geometry; same bounding box")
            geometry["stlSha256"] = file_sha256(root / "final.stl")
            self.assertFalse(render_record_is_current(record, geometry, root))
            self.assertEqual(generate.valid_render_records({"cube": record}, [geometry], Path(directory)), {})

    def test_modified_pass_or_missing_evidence_invalidates_render(self):
        for key in ("image", "mask", "anchors", "lineart", "depth"):
            with self.subTest(pass_name=key), tempfile.TemporaryDirectory() as directory:
                root, geometry, record = self.render_fixture(directory)
                (root / record[key]).write_bytes(b"modified pass")
                self.assertFalse(render_record_is_current(record, geometry, root))

    def test_renderer_code_change_invalidates_render(self):
        with tempfile.TemporaryDirectory() as directory:
            root, geometry, record = self.render_fixture(directory)
            record["rendererSourceSha256"] = "old-renderer-code"
            self.assertFalse(render_record_is_current(record, geometry, root))

    def test_dimensions_change_source_identity_but_definition_edits_do_not(self):
        changed = copy.deepcopy(self.cube)
        changed["definition"] = "Edited explanation"
        self.assertEqual(geometry_source_sha256(self.cube), geometry_source_sha256(changed))
        changed["sampleDims"][0]["value"] += 1
        self.assertNotEqual(geometry_source_sha256(self.cube), geometry_source_sha256(changed))

    def test_actual_cube_build_reuses_files_and_force_remeasures(self):
        with tempfile.TemporaryDirectory() as directory, patch.object(generate, "OUTPUT", Path(directory)), contextlib.redirect_stdout(io.StringIO()):
            with patch.object(sys, "argv", ["generate.py", "--id", "cube"]):
                self.assertEqual(generate.main(), 0)
            files = list(Path(directory).rglob("*.*"))
            before = {path: (file_sha256(path), path.stat().st_mtime_ns) for path in files}
            with patch.object(sys, "argv", ["generate.py", "--id", "cube"]), patch.object(generate, "measure_and_export", side_effect=AssertionError("Unchanged geometry was rebuilt")):
                self.assertEqual(generate.main(), 0)
            self.assertEqual(before, {path: (file_sha256(path), path.stat().st_mtime_ns) for path in files})
            measured = json.loads((Path(directory) / "cube/geometry.json").read_text())
            self.assertTrue(geometry_record_is_current(self.cube, measured, Path(directory) / "cube"))
            with patch.object(sys, "argv", ["generate.py", "--id", "cube", "--force"]), patch.object(generate, "measure_and_export", wraps=generate.measure_and_export) as export:
                self.assertEqual(generate.main(), 0)
                export.assert_called_once()
            (Path(directory) / "cube/final.stl").write_bytes(b"corrupted STL")
            self.assertFalse(geometry_record_is_current(self.cube, measured, Path(directory) / "cube"))

    def test_auto_renderer_does_not_launch_a_process_for_current_evidence(self):
        with tempfile.TemporaryDirectory() as directory, contextlib.redirect_stdout(io.StringIO()):
            project = Path(directory)
            geometry_root = project / "pipeline/output/geometry"
            geometry_root.mkdir(parents=True)
            root, geometry, record = self.render_fixture(geometry_root)
            (project/'content').mkdir()
            (project/'content/entries.yaml').write_text(yaml.safe_dump([self.cube]))
            geometry=generate.measure_and_export(self.cube,root)
            (root/'render/anchors.json').write_text(json.dumps({'sourceStlSha256':geometry['stlSha256'],'meshBoundsMm':geometry['brepBoundsMm']}))
            record=stamp_render_record(record,geometry,root,'cpu')
            (geometry_root / "manifest.json").write_text(json.dumps({"entries": [geometry], "renders": [record]}))
            with patch.object(render, "ROOT", project), patch.object(sys, "argv", ["render.py"]), patch.object(render.subprocess, "run", side_effect=AssertionError("An unchanged render launched a process")):
                self.assertEqual(render.main(), 0)

    def test_each_ocp_distribution_version_changes_geometry_identity(self):
        from importlib.metadata import version as actual_version,PackageNotFoundError
        for provider in ('cadquery-ocp','cadquery-ocp-novtk'):
            def environment(revision):
                def package_version(name):
                    if name==provider:return revision
                    if name in {'cadquery-ocp','cadquery-ocp-novtk'}:raise PackageNotFoundError(name)
                    return actual_version(name)
                return package_version
            with self.subTest(provider=provider):
                with patch.object(artifact_identity,'version',side_effect=environment('1.0')):
                    original=geometry_source_sha256(self.cube)
                with patch.object(artifact_identity,'version',side_effect=environment('2.0')):
                    self.assertNotEqual(original,geometry_source_sha256(self.cube))

    def test_loaded_ocp_module_version_changes_geometry_identity(self):
        import OCP
        original=geometry_source_sha256(self.cube)
        with patch.object(OCP,'__version__','different-kernel-fixture'):
            self.assertNotEqual(original,geometry_source_sha256(self.cube))

    def test_modified_raw_cleanup_evidence_invalidates_the_geometry_cache(self):
        entry = next(e for e in yaml.safe_load((ROOT / 'content/entries.yaml').read_text()) if e['id'] == 'dimple')
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            record = generate.measure_and_export(entry, root)
            self.assertGreater(record['exportCleanup']['removedZeroAreaFacets'], 0)
            self.assertTrue(geometry_record_is_current(entry, record, root))
            (root / 'raw-export.stl').write_bytes(b'changed raw export')
            self.assertFalse(geometry_record_is_current(entry, record, root))


if __name__ == "__main__":
    unittest.main()
