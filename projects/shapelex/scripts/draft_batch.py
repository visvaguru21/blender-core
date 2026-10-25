#!/usr/bin/env python3
"""Print a human-review-only drafting prompt for selected catalogue entries."""
from __future__ import annotations

import argparse
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
ENTRIES = ROOT / "content" / "entries.yaml"
CATEGORIES = ROOT / "content" / "categories.yaml"
CONFUSIONS = ROOT / "content" / "confusion-groups.yaml"


def make_prompt(entries: list[dict], categories: list[dict], confusion_groups: list[dict], *, category: str | None = None,
                ids: list[str] | None = None, limit: int = 25) -> str:
    by_id = {entry["id"]: entry for entry in entries}
    if ids:
        missing = [entry_id for entry_id in ids if entry_id not in by_id]
        if missing:
            raise ValueError(f"unknown catalogue id(s): {', '.join(missing)}")
        selected = [by_id[entry_id] for entry_id in ids]
    elif category:
        selected = [entry for entry in entries if entry["category"] == category][:limit]
        if not selected:
            raise ValueError(f"category has no entries: {category}")
    else:
        raise ValueError("choose --category or --ids")

    if any(entry["category"] != selected[0]["category"] for entry in selected):
        raise ValueError("all selected entries must belong to one category")
    category_record = next((item for item in categories if item["id"] == selected[0]["category"]), None)
    if category and any(entry["category"] != category for entry in selected):
        raise ValueError("all selected ids must belong to the selected category")
    category_ids = {item["id"] for item in categories}
    if any(entry["category"] not in category_ids for entry in selected):
        raise ValueError("selected entry uses an unknown category")
    selected_ids = {entry["id"] for entry in selected}
    related_ids = {
        link["id"]
        for entry in selected
        for link in entry.get("confusedWith", [])
        if link.get("id") in by_id
    }
    for group in confusion_groups:
        group_ids = {item["id"] for item in group.get("entries", [])}
        if group_ids.intersection(selected_ids):
            related_ids.update(group_ids - selected_ids)
    allowed_ids = sorted({entry["id"] for entry in entries if entry["category"] == selected[0]["category"]} | related_ids | selected_ids)
    terms = selected
    return "\n".join([
        "You are drafting review candidates for ShapeLex, a tool-neutral visual dictionary of 3D shapes and features.",
        "Use the repository schema at schema/entries.schema.json and match the existing content/entries.yaml format.",
        "Return only YAML documents separated by '---'. Keep id, code, category, family, and variant unchanged.",
        "Keep every result as an unreviewed draft. Never claim approval, invent standards, or write changes to a repository.",
        "Draft complete records using the supplied records as the baseline. Keep id, code, category, family, and variant unchanged.",
        "Propose a name change only when an authoritative source supports it, and explain the source in notes. Improve definitions, aliases, misspellings, and sampleDims only where evidence supports it.",
        "Definitions must be plain English and at most 140 characters. Keep aliases, software terms, and likely misspellings distinct.",
        "Each sampleDims item must use label, numeric value, and one of the schema units mm, deg, count, or none. Preserve 'Illustration scale' when no meaningful geometry parameter is known.",
        "Only reference ids from ALLOWED_IDS in confusedWith; explain each distinction in at most 160 characters.",
        "Do not infer exact geometry from a schematic illustration; flag uncertainty in notes for a reviewer.",
        "\nCATEGORY: " + (category_record["name"] if category_record else selected[0]["category"]),
        "BASE PART: " + (category_record.get("base", "unspecified") if category_record else "use the category base part"),
        "ALLOWED_IDS: " + ", ".join(allowed_ids),
        "TERMS:\n" + yaml.safe_dump(terms, allow_unicode=True, sort_keys=False).rstrip(),
    ]) + "\n"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    selection = parser.add_mutually_exclusive_group(required=True)
    selection.add_argument("--category", help="draft prompt for a category batch")
    selection.add_argument("--ids", nargs="+", help="draft prompt for exact catalogue ids")
    parser.add_argument("--limit", type=int, default=25, help="maximum category entries (default: 25)")
    args = parser.parse_args()
    if args.limit < 1 or args.limit > 50:
        parser.error("--limit must be from 1 to 50")
    entries = yaml.safe_load(ENTRIES.read_text(encoding="utf-8"))
    categories = yaml.safe_load(CATEGORIES.read_text(encoding="utf-8"))
    confusion_groups = yaml.safe_load(CONFUSIONS.read_text(encoding="utf-8"))
    try:
        print(make_prompt(entries, categories, confusion_groups, category=args.category, ids=args.ids, limit=args.limit), end="")
    except ValueError as error:
        parser.error(str(error))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
