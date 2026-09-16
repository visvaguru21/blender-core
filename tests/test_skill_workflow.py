"""Run: python3 -m unittest discover -s tests -p test_skill_workflow.py -v

Set BLENDER_BIN to enable the real Blender smoke test. No CAD dependencies are
needed for the structural checks. Test artifacts live in an isolated temp folder.
"""

import ast
import json
import os
from pathlib import Path
import re
import subprocess
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[1]
SKILLS = ROOT / ".agents" / "skills"


class SkillWorkflowTests(unittest.TestCase):
    def test_discovery_and_frontmatter(self):
        config = json.loads((ROOT / "opencode.json").read_text())
        self.assertEqual(config["$schema"], "https://opencode.ai/config.json")
        self.assertIn(".agents/skills", config["skills"]["paths"])
        for path in config["instructions"]:
            self.assertTrue((ROOT / path).is_file())
        files = list(SKILLS.glob("*/SKILL.md"))
        self.assertTrue(files, "No skills discovered")
        instructions = (ROOT / ".agents" / "AGENTS.md").read_text()
        routed = set(re.findall(r"^\|[^\n|]+\| `([a-z0-9-]+)` \|$", instructions, re.M))
        self.assertEqual({path.parent.name for path in files}, routed)
        for path in files:
            with self.subTest(skill=path.parent.name):
                text = path.read_text()
                self.assertTrue(text.startswith("---\n"), "Frontmatter must be first")
                frontmatter = text.split("---", 2)[1]
                name = re.search(r"^name: (.+)$", frontmatter, re.M).group(1)
                self.assertEqual(name, path.parent.name)
                self.assertRegex(name, r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
                self.assertLessEqual(len(name), 64)
                self.assertRegex(frontmatter.replace("\n", " "), r"description:.*?Use (?:this skill )?(?:when|for|to|after) .+")
                self.assertNotIn("file:///", text)

    def test_markdown_links(self):
        files = list(SKILLS.glob("*/SKILL.md"))
        files += list(SKILLS.glob("*/resources/*.md"))
        files += [ROOT / "docs" / "SKILLS_GUIDE.md", ROOT / "README.md"]
        for path in files:
            for target in re.findall(r"\[[^\]]*\]\(([^)]+)\)", path.read_text()):
                if "://" not in target and not target.startswith("#"):
                    self.assertTrue((path.parent / target.split("#")[0]).exists(),
                                    f"Broken link in {path}: {target}")

    def test_helpers_parse(self):
        for path in (SKILLS / "blueprint-to-3d-model" / "blender_scripts").glob("*.py"):
            with self.subTest(script=path.name):
                ast.parse(path.read_text(), filename=str(path))

    @unittest.skipUnless(os.environ.get("BLENDER_BIN"), "Set BLENDER_BIN for real Blender integration")
    def test_blender_smoke(self):
        with tempfile.TemporaryDirectory(prefix="blender-skills-") as temp:
            result = subprocess.run(
                [os.environ["BLENDER_BIN"], "--background", "--factory-startup",
                 "--python-exit-code", "1", "--python",
                 str(ROOT / "tests" / "blender_workflow_smoke.py"), "--", temp],
                capture_output=True, text=True, timeout=180,
            )
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            self.assertIn("BLENDER_WORKFLOW_SMOKE_PASS", result.stdout)


if __name__ == "__main__":
    unittest.main()
