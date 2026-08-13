#!/usr/bin/env python3
"""Self-linter for blueprint-to-3d-model skill bundle: checks SKILL.md line count (<=180), frontmatter, and file links."""

import argparse
import os
import re
import sys


def lint_skill(skill_dir):
    skill_md_path = os.path.join(skill_dir, "SKILL.md")
    if not os.path.exists(skill_md_path):
        return False, [f"SKILL.md missing at {skill_md_path}"]

    errors = []

    # 1. Line Count Check
    with open(skill_md_path, "r", encoding="utf-8") as f:
        lines = f.readlines()

    line_count = len(lines)
    if line_count > 180:
        errors.append(f"SKILL.md line count ({line_count}) exceeds maximum threshold of 180 lines.")

    content = "".join(lines)

    # 2. YAML Frontmatter Check
    frontmatter_match = re.match(r"^---\n(.*?)\n---", content, re.DOTALL)
    if not frontmatter_match:
        errors.append("SKILL.md missing valid YAML frontmatter delimiter (---).")
    else:
        fm = frontmatter_match.group(1)
        if "name: blueprint-to-3d-model" not in fm:
            errors.append("SKILL.md frontmatter missing or incorrect 'name: blueprint-to-3d-model'.")
        if "description:" not in fm:
            errors.append("SKILL.md frontmatter missing 'description:'.")

    # 3. Check Internal File Links
    link_pattern = re.compile(r"[`'\"\(](resources/[a-zA-Z0-9_-]+\.md|scripts/[a-zA-Z0-9_-]+\.py|templates/[a-zA-Z0-9_.-]+|blender_scripts/[a-zA-Z0-9_-]+\.py)[`'\"\)]")
    matches = link_pattern.findall(content)
    for rel_path in set(matches):
        full_path = os.path.join(skill_dir, rel_path)
        if not os.path.exists(full_path):
            errors.append(f"Referenced file link does not exist: {rel_path}")

    passed = len(errors) == 0
    return passed, errors


def main():
    parser = argparse.ArgumentParser(description="Self-linter for blueprint-to-3d-model skill bundle.")
    parser.add_argument("--skill-dir", help="Path to skill root directory", default=None)
    args = parser.parse_args()

    if args.skill_dir:
        skill_dir = args.skill_dir
    else:
        script_dir = os.path.dirname(os.path.abspath(__file__))
        skill_dir = os.path.abspath(os.path.join(script_dir, ".."))

    print(f"Linting skill bundle at: {skill_dir}")
    passed, errors = lint_skill(skill_dir)

    if passed:
        print("✓ Skill lint passed successfully!")
        sys.exit(0)
    else:
        print(f"✗ Skill lint failed with {len(errors)} error(s):")
        for err in errors:
            print(f"  - {err}")
        sys.exit(1)


if __name__ == "__main__":
    main()
