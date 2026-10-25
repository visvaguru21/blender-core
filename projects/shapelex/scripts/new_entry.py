#!/usr/bin/env python3
"""Scaffold one clearly marked draft entry and allocate its stable catalogue code."""
from __future__ import annotations

import argparse
import re
import unicodedata
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_SOURCE = ROOT / "content" / "entries.yaml"
DEFAULT_CATEGORIES = ROOT / "content" / "categories.yaml"


def slugify(value: str) -> str:
    normalized = unicodedata.normalize("NFKD", value).encode("ascii", "ignore").decode("ascii").casefold()
    slug = re.sub(r"[^a-z0-9]+", "-", normalized).strip("-")
    if not slug:
        raise ValueError("Name must contain at least one ASCII letter or digit")
    return slug


def parse_dimension(value: str) -> dict:
    match = re.fullmatch(r"\s*(.+?)\s*=\s*(-?(?:\d+(?:\.\d*)?|\.\d+))\s*:\s*(mm|deg|count|none)\s*", value)
    if not match:
        raise ValueError(f"Invalid dimension {value!r}; use LABEL=VALUE:UNIT, for example Width=40:mm")
    label, number, unit = match.groups()
    numeric = float(number)
    return {"label": label, "value": int(numeric) if numeric.is_integer() else numeric, "unit": unit}


def scaffold(entries: list[dict], categories: list[dict], category_id: str, name: str,
             definition: str | None = None, dimensions: list[str] | None = None) -> dict:
    category = next((item for item in categories if item["id"] == category_id), None)
    if category is None:
        raise ValueError(f"Unknown category {category_id!r}")
    entry_id = slugify(name)
    if any(item.get("id") == entry_id for item in entries):
        raise ValueError(f"Entry id {entry_id!r} already exists")
    if any(str(item.get("name", "")).casefold() == name.casefold() for item in entries):
        raise ValueError(f"Canonical name {name!r} already exists")
    prefix = category["code"]
    used_codes = {str(item.get("code", "")) for item in entries}
    next_number = max((int(code.rsplit("-", 1)[1]) for code in used_codes
                      if code.startswith(prefix + "-") and code.rsplit("-", 1)[1].isdigit()), default=0) + 1
    while f"{prefix}-{next_number:03d}" in used_codes:
        next_number += 1
    sample_dims = [parse_dimension(value) for value in dimensions or []]
    if not sample_dims:
        sample_dims = [{"label": "Illustration scale", "value": 40, "unit": "mm"}]
    return {
        "id": entry_id,
        "code": f"{prefix}-{next_number:03d}",
        "name": name.strip(),
        "baseTerm": name.strip(),
        "category": category_id,
        "definition": definition or "TODO: add a precise, tool-neutral definition.",
        "aliases": [],
        "hiddenAliases": [],
        "misspellings": [],
        "family": category_id,
        "variant": f"draft-{entry_id}",
        "sampleDims": sample_dims,
        "contentStatus": "draft-imported",
        "plateStatus": "draft-review-needed",
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--category", required=True, help="Category id, for example enclosure")
    parser.add_argument("--name", required=True, help="Canonical display name")
    parser.add_argument("--definition", help="Precise tool-neutral definition; omitted entries remain TODO drafts")
    parser.add_argument("--dimension", action="append", default=[], help="Sample dimension LABEL=VALUE:UNIT; may be repeated")
    parser.add_argument("--write", action="store_true", help="Append the draft to content/entries.yaml")
    parser.add_argument("--source", type=Path, default=DEFAULT_SOURCE, help=argparse.SUPPRESS)
    args = parser.parse_args()

    entries = yaml.safe_load(args.source.read_text(encoding="utf-8")) or []
    categories = yaml.safe_load(DEFAULT_CATEGORIES.read_text(encoding="utf-8")) or []
    try:
        entry = scaffold(entries, categories, args.category, args.name, args.definition, args.dimension)
    except ValueError as error:
        parser.error(str(error))
    snippet = yaml.safe_dump([entry], sort_keys=False, allow_unicode=True, default_flow_style=False)
    if args.write:
        with args.source.open("a", encoding="utf-8") as source:
            if args.source.stat().st_size and not args.source.read_bytes().endswith(b"\n"):
                source.write("\n")
            source.write(snippet)
        print(f"Added draft {entry['code']} {entry['name']} to {args.source}")
    else:
        print(snippet, end="")
        print("# Preview only. Add --write to append this draft.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
