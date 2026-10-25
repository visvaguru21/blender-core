"""Batch prompt generation is deterministic and never mutates catalogue sources."""
from pathlib import Path
import subprocess
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]


class DraftBatchTests(unittest.TestCase):
    def test_category_prompt_is_bounded_and_uses_real_allowed_ids(self):
        source = ROOT / "content/entries.yaml"
        before = source.read_bytes()
        result = subprocess.run(
            [sys.executable, str(ROOT / "scripts/draft_batch.py"), "--category", "edge", "--limit", "2"],
            check=True, capture_output=True, text=True,
        )
        self.assertIn("BASE PART: block-60x40x20", result.stdout)
        self.assertIn("id: bevel", result.stdout)
        self.assertIn("id: fillet", result.stdout)
        self.assertIn("ALLOWED_IDS:", result.stdout)
        self.assertIn("code: EDG-001", result.stdout)
        self.assertIn("category: edge", result.stdout)
        self.assertIn("Keep every result as an unreviewed draft", result.stdout)
        self.assertEqual(source.read_bytes(), before)

    def test_unknown_ids_fail_without_writing_content(self):
        result = subprocess.run(
            [sys.executable, str(ROOT / "scripts/draft_batch.py"), "--ids", "not-a-real-entry"],
            capture_output=True, text=True,
        )
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("unknown catalogue id", result.stderr)
