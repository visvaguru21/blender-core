"""The generated editor schema accepts canonical content and rejects invalid records."""
import json
from pathlib import Path
import subprocess
import sys
import unittest

import jsonschema
import yaml

ROOT = Path(__file__).resolve().parents[1]


class EntrySchemaTests(unittest.TestCase):
    def test_generated_schema_is_deterministic_and_validates_every_entry(self):
        schema_path = ROOT / "schema/entries.schema.json"
        before = schema_path.read_bytes()
        subprocess.run([sys.executable, str(ROOT / "scripts/generate_entry_schema.py")], check=True, capture_output=True, text=True)
        self.assertEqual(schema_path.read_bytes(), before)
        schema = json.loads(before)
        entries = yaml.safe_load((ROOT / "content/entries.yaml").read_text(encoding="utf-8"))
        jsonschema.Draft202012Validator.check_schema(schema)
        jsonschema.Draft202012Validator(schema).validate(entries)

    def test_schema_rejects_invalid_dimensions_and_unknown_categories(self):
        schema = json.loads((ROOT / "schema/entries.schema.json").read_text(encoding="utf-8"))
        validator = jsonschema.Draft202012Validator(schema)
        valid = yaml.safe_load((ROOT / "content/entries.yaml").read_text(encoding="utf-8"))[0]
        invalid_unit = json.loads(json.dumps(valid))
        invalid_unit["sampleDims"][0]["unit"] = "inch-ish"
        self.assertTrue(list(validator.iter_errors([invalid_unit])))
        invalid_category = json.loads(json.dumps(valid))
        invalid_category["category"] = "imaginary"
        self.assertTrue(list(validator.iter_errors([invalid_category])))

    def test_new_entry_scaffold_matches_the_schema_without_writing(self):
        schema = json.loads((ROOT / "schema/entries.schema.json").read_text(encoding="utf-8"))
        result = subprocess.run(
            [sys.executable, str(ROOT / "scripts/new_entry.py"), "--category", "enclosure", "--name", "Schema Fixture Only"],
            check=True, capture_output=True, text=True,
        )
        entry = yaml.safe_load(result.stdout)[0]
        jsonschema.Draft202012Validator(schema).validate([entry])
