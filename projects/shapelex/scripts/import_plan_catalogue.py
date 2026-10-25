#!/usr/bin/env python3
"""Import the plan's markdown master tables as reviewable catalogue drafts."""

from __future__ import annotations

import argparse
from collections import Counter
import hashlib
import re
import unicodedata
from pathlib import Path

import yaml

from build_catalog import CATEGORIES, ROOT


SECTION_TO_CATEGORY = {
    "EDG": "edge", "CRN": "corner", "S2D": "shape-2d", "SEC": "section",
    "SOL": "solid", "PLY": "polyhedron", "CRV": "curve", "SRF": "surface",
    "HOL": "hole", "SLT": "slot", "PRO": "protrusion", "REC": "recess",
    "TEX": "texture", "PAT": "pattern", "CON": "construction", "DEF": "deformation",
    "FST": "thread-fastener", "PTX": "power-transmission", "SPR": "spring-flexure",
    "HNG": "hinge-joint", "FIT": "fit-assembly", "JNT": "joinery", "SHM": "sheet-metal",
    "MLD": "molding-casting", "MCH": "machining", "WLD": "weld", "ENC": "enclosure",
    "HDL": "handle", "ARC": "architecture", "FUR": "furniture", "PRN": "print-3d",
    "CNT": "continuity", "TOP": "topology", "VEW": "view", "DIM": "dimension-gdt",
    "FRE": "freeform-lattice", "JWL": "jewelry",
}


def clean_cell(value: str) -> str:
    value = re.sub(r"<br\s*/?>", "; ", value, flags=re.I)
    value = re.sub(r"[*`_]", "", value)
    value = re.sub(r"\s*[★☆†‡]+\s*", " ", value)
    value = re.sub(r"\s+", " ", value).strip()
    return "" if value.casefold() in {"—", "–", "-", "n/a", "none"} else value


def slug(value: str) -> str:
    value = unicodedata.normalize("NFKD", value).encode("ascii", "ignore").decode().casefold()
    return re.sub(r"[^a-z0-9]+", "-", value).strip("-") or "shape"


def parse_rows(markdown: str) -> list[dict]:
    rows: list[dict] = []
    sections = re.split(r"(?=^### 11\.\d+ )", markdown, flags=re.M)
    for section in sections:
        if not section.startswith("### 11."):
            continue
        heading = section.splitlines()[0]
        match = re.match(r"^### 11\.\d+ .*?\(([A-Z0-9]{3})\)", heading)
        if not match:
            continue
        code = match.group(1)
        category = SECTION_TO_CATEGORY.get(code)
        if not category:
            continue
        for line in section.splitlines()[1:]:
            if line.startswith("## "):
                break
            if not line.startswith("|") or "---" in line or "Standard name" in line:
                continue
            columns = [column.strip() for column in line.strip("|").split("|")]
            if len(columns) < 3 or not clean_cell(columns[0]):
                continue
            rows.append({"code": code, "category": category, "name": clean_cell(columns[0]),
                         "aliases": clean_cell(columns[1]), "definition": clean_cell(columns[2])})
    return rows


def sample_dimensions(name: str, definition: str) -> list[dict]:
    text = f"{name} {definition}".casefold()
    if "angle" in text or "degree" in text:
        return [{"label": "Angle", "value": 45, "unit": "deg"}]
    if "diameter" in text or "bore" in text or "shaft" in text:
        return [{"label": "Diameter", "value": 20, "unit": "mm"}]
    if "radius" in text or "fillet" in text or "round" in text:
        return [{"label": "Radius", "value": 3, "unit": "mm"}]
    if "pitch" in text or "thread" in text or "tooth" in text:
        return [{"label": "Pitch", "value": 2, "unit": "mm"}]
    if any(word in text for word in ("width", "span", "length", "height", "depth", "thickness")):
        return [{"label": "Reference span", "value": 40, "unit": "mm"}]
    return [{"label": "Illustration scale", "value": 40, "unit": "mm"}]


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("plan", type=Path, help="Implementation plan Markdown")
    parser.add_argument("--write", action="store_true", help="Append missing master-list terms to content/entries.yaml")
    args = parser.parse_args()
    source = ROOT / "content" / "entries.yaml"
    entries = yaml.safe_load(source.read_text(encoding="utf-8"))
    # Re-importing replaces only this tool's generated drafts; authored MVP
    # records and their reviewed fields remain intact.
    entries = [entry for entry in entries if entry.get("contentStatus") != "draft-imported"]
    plan_text = args.plan.read_text(encoding="utf-8")
    rows = parse_rows(plan_text)
    names = {entry["name"].casefold() for entry in entries}
    new = [row for row in rows if row["name"].casefold() not in names]
    duplicate_names = {name for name in (row["name"].casefold() for row in rows)
                       if sum(row["name"].casefold() == name for row in rows) > 1}
    used_ids = {entry["id"] for entry in entries}
    next_code = {}
    for category in CATEGORIES:
        prefix = CATEGORIES[category][0]
        next_code[category] = max((int(entry["code"].split("-")[-1]) for entry in entries
                                   if entry["code"].startswith(prefix + "-")), default=0) + 1
    additions = []
    final_names = {entry["name"].casefold() for entry in entries}
    for row in new:
        name = row["name"]
        if name.casefold() in duplicate_names:
            qualifier = CATEGORIES[row["category"]][1].split(" & ")[0].split(",")[0].casefold()
            name = f"{name} ({qualifier})"
        final_names.add(name.casefold())
    for row in new:
        category, name = row["category"], row["name"]
        if name.casefold() in duplicate_names:
            qualifier = CATEGORIES[category][1].split(" & ")[0].split(",")[0].casefold()
            name = f"{name} ({qualifier})"
        entry_id = slug(name)
        if entry_id in used_ids:
            entry_id = f"{category}-{entry_id}"
        serial = 2
        base_id = entry_id
        while entry_id in used_ids:
            entry_id = f"{base_id}-{serial}"
            serial += 1
        used_ids.add(entry_id)
        aliases = []
        if row["aliases"]:
            aliases = [alias.strip() for alias in re.split(r"[,;]", row["aliases"])
                       if alias.strip() and alias.strip().casefold() not in final_names]
        definition = row["definition"] or f"A commonly used {CATEGORIES[category][1].casefold()} term."
        if len(definition) > 140:
            definition = definition[:137].rsplit(" ", 1)[0].rstrip(".,;:") + "…"
        prefix = CATEGORIES[category][0]
        entry = {
            "id": entry_id, "code": f"{prefix}-{next_code[category]:03d}", "name": name,
            "category": category, "definition": definition, "aliases": aliases,
            # Drafts must not accidentally select a reviewed CAD family merely
            # because their vocabulary name happens to share a builder slug.
            "family": category, "variant": f"draft-{slug(name)}",
            "sampleDims": sample_dimensions(name, definition),
            "contentStatus": "draft-imported", "plateStatus": "schematic-review-needed",
        }
        next_code[category] += 1
        additions.append(entry)
    combined = entries + additions
    canonical_owner = {entry["name"].casefold(): entry["id"] for entry in combined}
    naming_decisions = []
    field_names = {"aliases": "alias", "hiddenAliases": "hidden alias", "misspellings": "misspelling"}
    for entry in combined:
        for field in ("aliases", "hiddenAliases", "misspellings"):
            kept = []
            for alias in entry.get(field, []):
                owner = canonical_owner.get(alias.casefold().strip())
                if owner is not None and owner != entry["id"]:
                    naming_decisions.append(f"- {entry['id']}: removed {field_names[field]} `{alias}` because `{canonical_owner[alias.casefold().strip()]}` is now its canonical term.")
                else:
                    kept.append(alias)
            if field in entry:
                entry[field] = kept
    print(f"Parsed {len(rows)} plan rows; {len(additions)} new drafts; {len(entries) + len(additions)} total entries.")
    if args.write:
        source.write_text(yaml.safe_dump(combined, sort_keys=False, allow_unicode=True, width=110), encoding="utf-8")
        decision_path = ROOT / "content" / "plan-import-naming-decisions.md"
        decision_path.write_text("# Plan import naming decisions\n\nAlias conflicts resolved against canonical names in the master list.\n\n" + "\n".join(naming_decisions) + "\n", encoding="utf-8")
        audit = {
            "sourceFile": args.plan.name,
            "sourceSha256": hashlib.sha256(plan_text.encode("utf-8")).hexdigest(),
            "planMasterRows": len(rows),
            "draftRowsImported": len(additions),
            "authoredTermsOutsideMasterList": len(entries) + len(additions) - len(rows),
            "totalEntries": len(entries) + len(additions),
            "rowsBySectionCode": dict(sorted(Counter(row["code"] for row in rows).items())),
        }
        (ROOT / "content" / "master-catalogue-import.json").write_text(yaml.safe_dump(audit, sort_keys=False, allow_unicode=True), encoding="utf-8")
        print(f"Updated {source}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
