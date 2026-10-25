import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from new_entry import parse_dimension, scaffold  # noqa: E402


class NewEntryTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.categories = yaml.safe_load((ROOT / "content" / "categories.yaml").read_text())

    def test_scaffold_allocates_next_free_category_code_and_stays_a_draft(self):
        entries = [
            {"id": "existing-one", "code": "ENC-001", "name": "Existing One"},
            {"id": "existing-three", "code": "ENC-003", "name": "Existing Three"},
        ]
        entry = scaffold(entries, self.categories, "enclosure", "Cable Gland", "Sealed cable entry.", ["Diameter=12.5:mm"])
        self.assertEqual(entry["id"], "cable-gland")
        self.assertEqual(entry["code"], "ENC-004")
        self.assertEqual(entry["sampleDims"], [{"label": "Diameter", "value": 12.5, "unit": "mm"}])
        self.assertEqual(entry["contentStatus"], "draft-imported")
        self.assertTrue(entry["variant"].startswith("draft-"))

    def test_scaffold_normalizes_names_and_rejects_duplicate_ids_or_names(self):
        self.assertEqual(scaffold([], self.categories, "jewelry", "Café Finial")["id"], "cafe-finial")
        with self.assertRaisesRegex(ValueError, "already exists"):
            scaffold([{"id": "cable-gland", "name": "Cable gland"}], self.categories, "enclosure", "Cable Gland")
        with self.assertRaisesRegex(ValueError, "already exists"):
            scaffold([{"id": "other", "name": "Cable Gland"}], self.categories, "enclosure", "Cable Gland")

    def test_dimension_parser_rejects_malformed_or_unknown_units(self):
        self.assertEqual(parse_dimension("Count=8:count"), {"label": "Count", "value": 8, "unit": "count"})
        with self.assertRaisesRegex(ValueError, "use LABEL=VALUE:UNIT"):
            parse_dimension("Width:forty millimetres")
        with self.assertRaisesRegex(ValueError, "use LABEL=VALUE:UNIT"):
            parse_dimension("Width=40:inch")

    def test_cli_preview_is_non_mutating_and_write_appends_a_draft(self):
        with tempfile.TemporaryDirectory() as temp:
            source = Path(temp) / "entries.yaml"
            source.write_text("")
            base = [sys.executable, str(ROOT / "scripts" / "new_entry.py"), "--source", str(source), "--category", "enclosure", "--name", "Cable Gland"]
            preview = subprocess.run(base, cwd=ROOT, check=True, capture_output=True, text=True)
            self.assertIn("ENC-001", preview.stdout)
            self.assertEqual(source.read_text(), "")
            written = subprocess.run(base + ["--write"], cwd=ROOT, check=True, capture_output=True, text=True)
            self.assertIn("Added draft ENC-001 Cable Gland", written.stdout)
            entries = yaml.safe_load(source.read_text())
            self.assertEqual(len(entries), 1)
            self.assertEqual(entries[0]["contentStatus"], "draft-imported")


if __name__ == "__main__":
    unittest.main()
