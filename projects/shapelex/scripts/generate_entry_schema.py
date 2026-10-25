#!/usr/bin/env python3
"""Generate the editor schema for the canonical ShapeLex YAML catalogue."""
from __future__ import annotations

import json
from pathlib import Path

import yaml
from locking_diagrams import RECIPES

ROOT = Path(__file__).resolve().parents[1]
TAXONOMY = ROOT / "content" / "categories.yaml"
OUTPUT = ROOT / "schema" / "entries.schema.json"


def build_schema() -> dict:
    categories = [item["id"] for item in yaml.safe_load(TAXONOMY.read_text(encoding="utf-8"))]
    string_list = {"type": "array", "items": {"type": "string"}}
    entry = {
        "type": "object",
        "additionalProperties": False,
        "required": ["id", "code", "name", "category", "definition", "family", "variant", "sampleDims"],
        "allOf": [{"if": {"properties": {"category": {"const": "locking"}}},
                   "then": {"required": ["lockingGroup", "retentionPrinciple", "releaseAction", "lockingFeature", "lockingDiagram"]}}],
        "properties": {
            "id": {"type": "string", "pattern": "^[a-z0-9]+(-[a-z0-9]+)*$"},
            "code": {"type": "string", "pattern": "^[A-Z0-9]{3}-[0-9]{3}$"},
            "name": {"type": "string", "minLength": 1},
            "baseTerm": {"type": "string", "minLength": 1},
            "category": {"type": "string", "enum": categories},
            "definition": {"type": "string", "maxLength": 140},
            "family": {"type": "string", "minLength": 1},
            "variant": {"type": "string", "minLength": 1},
            "aliases": string_list,
            "hiddenAliases": string_list,
            "misspellings": string_list,
            "relatedCategories": {"type": "array", "uniqueItems": True, "items": {"type": "string", "enum": categories}},
            "lockingGroup": {"type": "string", "enum": [g["id"] for g in yaml.safe_load((ROOT / "content/locking-library.yaml").read_text())["groups"]]},
            "retentionPrinciple": {"type": "string", "minLength": 1},
            "releaseAction": {"type": "string", "minLength": 1},
            "lockingFeature": {"type": "string", "minLength": 1, "maxLength": 44},
            "lockingDiagram": {"type": "string", "enum": sorted(RECIPES)},
            "referenceUrls": {"type": "array", "items": {"type": "string", "pattern": "^https://"}},
            "tags": string_list,
            "priorityTags": string_list,
            "confusedWith": {
                "type": "array",
                "items": {
                    "type": "object",
                    "additionalProperties": False,
                    "required": ["id", "difference"],
                    "properties": {
                        "id": {"type": "string", "pattern": "^[a-z0-9]+(-[a-z0-9]+)*$"},
                        "difference": {"type": "string", "maxLength": 160},
                    },
                },
            },
            "notes": {"oneOf": [{"type": "string"}, string_list]},
            "contentStatus": {"type": "string", "enum": ["draft-imported"]},
            "plateStatus": {"type": "string", "enum": ["schematic-review-needed", "draft-review-needed"]},
            "sampleDims": {
                "type": "array",
                "minItems": 1,
                "items": {
                    "type": "object",
                    "additionalProperties": False,
                    "required": ["label", "value", "unit"],
                    "properties": {
                        "label": {"type": "string", "minLength": 1},
                        "value": {"type": "number"},
                        "unit": {"type": "string", "enum": ["mm", "deg", "count", "none"]},
                    },
                },
            },
        },
    }
    return {
        "$schema": "https://json-schema.org/draft/2020-12/schema",
        "$id": "https://shapelex.local/schema/entries.schema.json",
        "title": "ShapeLex catalogue entries",
        "description": "Schema for content/entries.yaml. Cross-entry naming, code-prefix and relationship rules are checked by scripts/build_catalog.py.",
        "type": "array",
        "items": entry,
    }


def main() -> int:
    schema = build_schema()
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    payload = json.dumps(schema, ensure_ascii=False, indent=2) + "\n"
    if not OUTPUT.exists() or OUTPUT.read_text(encoding="utf-8") != payload:
        OUTPUT.write_text(payload, encoding="utf-8")
        print(f"Generated {OUTPUT.relative_to(ROOT)}")
    else:
        print(f"Schema is current: {OUTPUT.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
