#!/usr/bin/env python3
"""Validate ShapeLex source YAML and emit the static search data and SVG plates."""

from __future__ import annotations

import html
import hashlib
import base64
import gzip
from io import BytesIO
from functools import lru_cache
import json
import math
import re
import shutil
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

from PIL import Image, ImageFont
import yaml
from jsonschema import Draft202012Validator

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "pipeline" / "geometry"))
from artifact_identity import geometry_record_is_current, render_record_is_current, write_bytes_if_changed
from review_identity import review_fingerprint
from portable_fonts import embed_plate_fonts, fallback_text_width
from section_plate import INSET_BOX, boxes_overlap, cad_image_layout, section_markup as measured_section_markup
from curve_profiles import curve_vector
from locking_diagrams import locking_diagram
from vector_examples import drafting_override
SOURCE = ROOT / "content" / "entries.yaml"
TAXONOMY_SOURCE = ROOT / "content" / "categories.yaml"
CONFUSIONS_SOURCE = ROOT / "content" / "confusion-groups.yaml"
SEARCH_MAPPINGS_SOURCE = ROOT / "content" / "search-mappings.yaml"
REVIEW_STATE_SOURCE = ROOT / "content" / "review-state.json"
DATA_OUT = ROOT / "public" / "data" / "catalogue.json"
PLATES_OUT = ROOT / "public" / "plates"
GEOMETRY_SOURCE = ROOT / "pipeline" / "output" / "geometry"
GEOMETRY_OUT = ROOT / "public" / "geometry"
COVERAGE_OUT = ROOT / "public" / "data" / "plate-coverage.json"

CATEGORIES = {
    "edge": ("EDG", "Edge treatments"),
    "corner": ("CRN", "Corners & blends"),
    "shape-2d": ("S2D", "2D shapes"),
    "section": ("SEC", "Sections & profiles"),
    "solid": ("SOL", "Solids & primitives"),
    "polyhedron": ("PLY", "Polyhedra"),
    "curve": ("CRV", "Curves & paths"),
    "surface": ("SRF", "Surfaces"),
    "hole": ("HOL", "Holes & bores"),
    "slot": ("SLT", "Slots & openings"),
    "protrusion": ("PRO", "Protrusions"),
    "recess": ("REC", "Recesses & grooves"),
    "texture": ("TEX", "Surface detail & texture"),
    "pattern": ("PAT", "Patterns & arrays"),
    "construction": ("CON", "Construction methods"),
    "deformation": ("DEF", "Deformations"),
    "thread-fastener": ("FST", "Threads & fasteners"),
    "power-transmission": ("PTX", "Power transmission"),
    "spring-flexure": ("SPR", "Springs & flexures"),
    "hinge-joint": ("HNG", "Hinges & joints"),
    "fit-assembly": ("FIT", "Fits & assembly"),
    "joinery": ("JNT", "Joinery"),
    "sheet-metal": ("SHM", "Sheet metal"),
    "molding-casting": ("MLD", "Molding & casting"),
    "machining": ("MCH", "Machining"),
    "weld": ("WLD", "Welds & fabrication"),
    "enclosure": ("ENC", "Enclosure features"),
    "handle": ("HDL", "Handles & grips"),
    "architecture": ("ARC", "Architecture"),
    "furniture": ("FUR", "Furniture"),
    "print-3d": ("PRN", "3D printing"),
    "continuity": ("CNT", "Surface continuity"),
    "topology": ("TOP", "Geometry & topology"),
    "view": ("VEW", "Views & projection"),
    "dimension-gdt": ("DIM", "Dimensioning & GD&T"),
    "freeform-lattice": ("FRE", "Freeform & lattice"),
    "jewelry": ("JWL", "Jewelry"),
    "locking": ("LCK", "Locks, Latches & Retention Mechanisms"),
}

NAVY = "#111827"
BLUE = "#1f2937"
PALE = "#ffe3cf"
ORANGE = "#ff7a1a"
MUTED = "#6b7280"

@lru_cache(maxsize=2)
def annotation_font(class_name):
    name, size = ('JetBrainsMono-Bold.ttf', 22) if class_name == 'dim-callout' else ('Inter-Bold.ttf', 24)
    return ImageFont.truetype(str(ROOT / 'pipeline/compose/fonts' / name), size)


def annotation_width(label, class_name):
    name, size = ('JetBrainsMono-Bold.ttf', 22) if class_name == 'dim-callout' else ('Inter-Bold.ttf', 24)
    return fallback_text_width(label, name, size)


FEATURE_SKETCH_VARIANTS = {
    "bevel", "fillet", "roundover", "cove", "ogee", "chamfer", "bullnose", "clipped-corner",
    "boss", "rib", "gusset", "pocket", "groove", "bezel", "lip", "bezel-setting", "corbel",
    "flange", "draft-angle", "elephant-foot", "face-offset", "thicken", "taper", "twist",
    "counterbore", "countersink", "spotface", "through", "blind", "keyway", "t-slot", "linear",
    "circular", "miter", "rack-pinion", "snap-fit", "dovetail", "weld",
}


def esc(value: object) -> str:
    return html.escape(str(value), quote=True)


def wrap_text(value: str, max_chars: int) -> list[str]:
    words = value.split()
    lines: list[str] = []
    current = ""
    for word in words:
        if current and len(current) + len(word) + 1 > max_chars:
            lines.append(current)
            current = word
        else:
            current = f"{current} {word}".strip()
    if current:
        lines.append(current)
    return lines


def sample_layout(entry: dict) -> tuple[list[str], int]:
    units={"mm":"mm","deg":"°","count":"count","none":""}
    text="   ·   ".join(f'{d["label"]} {d["value"]} {units[d["unit"]]}'.strip() for d in entry['sampleDims'])
    prefix="MECHANISM REFERENCE: " if entry['category']=='locking' else "SAMPLE DIMENSIONS: "
    for size in (20,18):
        lines=[];current=''
        for word in text.split():
            candidate=f'{current} {word}'.strip()
            measured=(prefix if not lines else '')+candidate
            if current and fallback_text_width(measured,'Inter-Regular.ttf',size)>1504:
                lines.append(current);current=word
            else:current=candidate
        if current:lines.append(current)
        if len(lines)<=2:return lines,size
    raise ValueError(f'{entry["id"]}: sample parameters exceed the measured two-line footer')


def validate_plate_text(entries: list[dict]) -> dict:
    title_lengths = [len(entry["name"]) for entry in entries]
    sample_lines = [len(sample_layout(entry)[0]) for entry in entries]
    definition_lines = [len(wrap_text(entry["definition"], 108)) for entry in entries]
    if max(title_lengths, default=0) > 44:
        raise ValueError("Plate title exceeds the shared 1600 px footer text budget")
    if max(sample_lines, default=0) > 2:
        raise ValueError("Sample dimension text exceeds the two-line footer layout")
    if max(definition_lines, default=0) > 2:
        raise ValueError("Definition exceeds the two-line footer layout")
    return {
        "passed": True,
        "titleCharacterLimit": 44,
        "longestTitleCharacters": max(title_lengths, default=0),
        "maxSampleDimensionLines": max(sample_lines, default=0),
        "maxDefinitionLines": max(definition_lines, default=0),
        "geometryCollisionCheck": "measured CAD annotations are checked separately against exact-camera silhouette masks",
    }


def validate(entries: list[dict]) -> None:
    errors: list[str] = []
    schema_path = ROOT / "schema" / "entries.schema.json"
    if not schema_path.is_file():
        errors.append("schema/entries.schema.json is missing; run scripts/generate_entry_schema.py")
    else:
        schema = json.loads(schema_path.read_text(encoding="utf-8"))
        for error in Draft202012Validator(schema).iter_errors(entries):
            path = ".".join(str(part) for part in error.absolute_path)
            location = f"entries[{path}]" if path else "entries"
            errors.append(f"{location}: {error.message}")
    ids: set[str] = set()
    names: dict[str, str] = {}
    aliases: dict[str, str] = {}
    codes: set[str] = set()
    for i, entry in enumerate(entries, 1):
        where = f"entries[{i}] ({entry.get('id', 'no id')})"
        required = {"id", "code", "name", "category", "definition", "family", "variant", "sampleDims"}
        missing = required - entry.keys()
        if missing:
            errors.append(f"{where}: missing {', '.join(sorted(missing))}")
            continue
        slug = entry["id"]
        if not isinstance(slug, str) or not re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", slug):
            errors.append(f"{where}: id must be a lowercase hyphenated slug")
        if slug in ids:
            errors.append(f"{where}: duplicate id")
        ids.add(slug)
        cat = entry["category"]
        if cat not in CATEGORIES:
            errors.append(f"{where}: unknown category {cat!r}")
            continue
        prefix = CATEGORIES[cat][0]
        code = entry["code"]
        if not isinstance(code, str) or not re.fullmatch(r"[A-Z0-9]{3}-\d{3}", code):
            errors.append(f"{where}: code must match AAA-000")
        elif not code.startswith(prefix + "-"):
            errors.append(f"{where}: code prefix must be {prefix}")
        elif code in codes:
            errors.append(f"{where}: duplicate code {code}")
        else:
            codes.add(code)
        if not isinstance(entry["name"], str) or not entry["name"].strip():
            errors.append(f"{where}: name is required")
        else:
            key = entry["name"].casefold().strip()
            if key in names:
                errors.append(f"{where}: duplicate canonical name (also {names[key]})")
            names[key] = slug
        if not isinstance(entry["definition"], str):
            errors.append(f"{where}: definition must be text")
        elif len(entry["definition"]) > 140:
            errors.append(f"{where}: definition exceeds 140 characters")
        if not isinstance(entry["sampleDims"], list) or not entry["sampleDims"]:
            errors.append(f"{where}: sampleDims must contain at least one dimension")
        for dim in entry.get("sampleDims", []):
            if not isinstance(dim, dict) or not {"label", "value", "unit"}.issubset(dim) or dim.get("unit") not in {"mm", "deg", "count", "none"}:
                errors.append(f"{where}: malformed sample dimension {dim!r}")
        for alias in entry.get("aliases", []) + entry.get("hiddenAliases", []) + entry.get("misspellings", []):
            akey = alias.casefold().strip()
            if akey:
                aliases[akey] = slug
    for alias, owner in aliases.items():
        if alias in names and names[alias] != owner:
            errors.append(f"alias {alias!r} for {owner} conflicts with canonical name of {names[alias]}")
    id_set = {entry["id"] for entry in entries}
    by_id = {entry["id"]: entry for entry in entries}
    for entry in entries:
        for link in entry.get("confusedWith", []):
            target = link.get("id")
            if target not in id_set:
                errors.append(f"{entry['id']}: confusedWith points to unknown id {target!r}")
            elif not any(other.get("id") == entry["id"] for other in by_id[target].get("confusedWith", [])):
                errors.append(f"{entry['id']}: confusion link to {target} must be symmetric")
    if errors:
        raise ValueError("Catalogue validation failed:\n- " + "\n- ".join(errors))


def merge_review_state(entries: list[dict]) -> None:
    if not REVIEW_STATE_SOURCE.exists():
        return
    review_state = json.loads(REVIEW_STATE_SOURCE.read_text(encoding="utf-8"))
    if not isinstance(review_state, dict):
        raise ValueError("review-state.json must contain an object keyed by entry id")
    entries_by_id = {entry["id"]: entry for entry in entries}
    for entry_id, review in review_state.items():
        if entry_id not in entries_by_id or not isinstance(review, dict) or review.get("status") not in {"approved", "rejected"}:
            raise ValueError(f"review-state.json contains invalid review for {entry_id!r}")
        for source_key, target_key in (("status", "reviewStatus"), ("reviewedBy", "reviewedBy"), ("reviewedAt", "reviewedAt"), ("note", "reviewNote")):
            if source_key in review:
                entries_by_id[entry_id][target_key] = review[source_key]
        entry = entries_by_id[entry_id]
        if not entry.get("reviewFingerprint") or review.get("fingerprint") != entry["reviewFingerprint"]:
            entry["previousReviewStatus"] = review["status"]
            entry["reviewStatus"] = "needs-review"
            entry["reviewOutdated"] = True


def line(x1: int, y1: int, x2: int, y2: int, color: str = BLUE, width: int = 3, dash: str = "") -> str:
    dash_attr = f' stroke-dasharray="{dash}"' if dash else ""
    return f'<line x1="{x1}" y1="{y1}" x2="{x2}" y2="{y2}" stroke="{color}" stroke-width="{width}" stroke-linecap="round"{dash_attr}/>'


def sampled_curve(points: list[tuple[float, float]]) -> str:
    return "M" + " L".join(f"{x:.2f} {y:.2f}" for x, y in points)


def curve_geometry(entry: dict) -> tuple[str, str]:
    """Generate dimension-bound illustrative vector paths for curve examples."""
    return curve_vector(entry)


def shape2d_markup(entry: dict) -> str:
    """Render dimension-bound vector examples for the reviewed 2D vocabulary."""
    values = {d["label"].casefold(): float(d["value"]) for d in entry["sampleDims"]}
    width = next((v for k, v in values.items() if "width" in k or "length" in k), 40.0)
    height = next((v for k, v in values.items() if "height" in k), 24.0)
    diameter = next((v for k, v in values.items() if "diameter" in k), None)
    radius_dim = values.get("radius")
    variant = entry["variant"]
    name = entry["name"].casefold()
    if diameter is not None:
        width = height = diameter
    elif radius_dim is not None:
        width = height = 2 * radius_dim
    if variant in {"circle", "quadrant", "sector", "circular-segment", "annular-sector", "crescent", "vesica-piscis", "arbelos", "salinon", "d-shape", "double-d", "scalloped-circle", "gear-outline-2d"}:
        height = width
    scale = min(220 / max(width, 1), 220 / max(height, 1))
    sx = sy = scale
    cx, cy = 390.0, 240.0

    def polygon(points: list[tuple[float, float]]) -> str:
        return "<polygon points=\"" + " ".join(f"{cx+x*sx:.2f},{cy+y*sy:.2f}" for x, y in points) + "\"/>"

    def regular(sides: int, inner: float | None = None) -> str:
        count = sides * 2 if inner is not None else sides
        pts = []
        for i in range(count):
            radius = (1 if inner is None or i % 2 == 0 else inner) * width / 2
            a = -math.pi / 2 + 2 * math.pi * i / count
            pts.append((radius * math.cos(a), radius * math.sin(a)))
        return polygon(pts)

    def parametric(exponent: float, lobes: int = 1, scallop: bool = False) -> str:
        points = []
        for i in range(361):
            a = 2 * math.pi * i / 360
            if exponent:
                c, s = math.cos(a), math.sin(a)
                x = math.copysign(abs(c) ** (2 / exponent), c) * width / 2
                y = math.copysign(abs(s) ** (2 / exponent), s) * height / 2
            else:
                modulation = (0.76 + 0.24 * math.cos(lobes * a)) if scallop else (0.82 + 0.18 * math.cos(lobes * a))
                x, y = width / 2 * modulation * math.cos(a), height / 2 * modulation * math.sin(a)
            points.append((cx + sx * x, cy + sy * y))
        return '<path d="' + "M" + " L".join(f"{x:.2f} {y:.2f}" for x, y in points) + ' Z"/>'

    if name in {"circle", "ellipse", "oval", "ovoid"}:
        if name == "oval":
            shape = parametric(3.0)
        elif name == "ovoid":
            shape = '<path d="M390 140 C320 205 305 260 330 300 C355 342 435 340 460 295 C482 255 445 185 390 140Z"/>'
        else:
            shape = f'<ellipse cx="{cx:g}" cy="{cy:g}" rx="{width*sx/2:g}" ry="{height*sy/2:g}"/>'
    elif name in {"semicircle", "quadrant", "sector", "circular segment", "annular sector"}:
        angle = values.get("angle", 180.0 if name == "semicircle" else 90.0)
        theta = math.radians(max(1.0, min(359.0, angle)))
        start, end = (0.0, theta) if name == "quadrant" else (-theta / 2, theta / 2)
        if name == "circular segment" and "angle" not in values:
            theta = math.radians(130)
            start, end = -theta / 2, theta / 2
        rx, ry = width * sx / 2, height * sy / 2
        p0 = (cx + rx * math.cos(start), cy + ry * math.sin(start))
        p1 = (cx + rx * math.cos(end), cy + ry * math.sin(end))
        arc = f"M{p0[0]:.2f} {p0[1]:.2f} A{rx:.2f} {ry:.2f} 0 {1 if angle > 180 else 0} 1 {p1[0]:.2f} {p1[1]:.2f}"
        if name in {"sector", "quadrant"}: shape = f'<path d="{arc} L{cx:g} {cy:g} Z"/>'
        elif name == "annular sector": shape = f'<path d="{arc} M{cx + rx*.65*math.cos(end):.2f} {cy + ry*.65*math.sin(end):.2f} A{rx*.65:.2f} {ry*.65:.2f} 0 {1 if angle > 180 else 0} 0 {cx + rx*.65*math.cos(start):.2f} {cy + ry*.65*math.sin(start):.2f} Z"/>'
        else: shape = f'<path d="{arc} Z"/>'
    elif name in {"annulus"}:
        r2 = values.get("inner diameter", width * .48) / max(values.get("outer diameter", width), 1) * 110
        shape = f'<path fill-rule="evenodd" d="M390 130a110 110 0 1 0 0 220a110 110 0 1 0 0-220 M390 {240-r2:g}a{r2:g} {r2:g} 0 1 1 0 {2*r2:g}a{r2:g} {r2:g} 0 1 1 0 {-2*r2:g}Z"/>'
    elif name == "crescent":
        shape = '<path d="M390 130 A110 110 0 1 0 455 150 A82 82 0 0 1 390 130 Z"/>'
    elif name == "vesica piscis":
        shape = '<path d="M390 125 A100 100 0 0 1 390 325 A100 100 0 0 1 390 125 Z"/>'
    elif name in {"equilateral triangle", "isosceles triangle", "right triangle", "scalene triangle", "obtuse triangle", "rounded triangle"}:
        pts = [(0, -height/2), (-width/2, height/2), (width/2, height/2)]
        if name == "equilateral triangle": pts = [(-width/2, height/3), (width/2, height/3), (0, -2*height/3)]
        if name == "right triangle": pts = [(-width/2,-height/2),(-width/2,height/2),(width/2,height/2)]
        if name == "scalene triangle": pts = [(-width*.42,height*.5),(width*.42,height*.32),(width*.05,-height*.5)]
        if name == "obtuse triangle": pts = [(-width/2,height*.25),(width/2,height*.5),(-width*.1,-height*.5)]
        shape = '<path d="M300 300 Q300 290 310 285 L470 285 Q480 285 480 300 Z"/>' if name == "rounded triangle" else polygon(pts)
    elif name in {"square", "rectangle", "rounded rectangle", "stadium", "chamfered rectangle", "tombstone shape"}:
        x, y = cx-width*sx/2, cy-height*sy/2
        w, h = width*sx, height*sy
        if name == "rounded rectangle": shape = f'<rect x="{x:g}" y="{y:g}" width="{w:g}" height="{h:g}" rx="25"/>'
        elif name == "stadium": shape = f'<rect x="{x:g}" y="{y:g}" width="{w:g}" height="{h:g}" rx="{h/2:g}"/>'
        elif name == "chamfered rectangle": shape = polygon([(-width/2+4,-height/2), (width/2-4,-height/2), (width/2,-height/2+4), (width/2,height/2-4), (width/2-4,height/2), (-width/2+4,height/2),(-width/2,height/2-4),(-width/2,-height/2+4)])
        elif name == "tombstone shape": shape = '<path d="M300 320V205a90 90 0 0 1 180 0v115Z"/>'
        elif name == "square":
            side = min(w, h)
            shape = f'<rect x="{cx-side/2:g}" y="{cy-side/2:g}" width="{side:g}" height="{side:g}"/>'
        else: shape = f'<rect x="{x:g}" y="{y:g}" width="{w:g}" height="{h:g}"/>'
    elif name in {"pentagon", "hexagon", "heptagon", "octagon", "decagon", "dodecagon", "pentagram", "star polygon", "hexagram", "rounded polygon", "gear outline (2d)"}:
        sides = {"pentagon":5,"hexagon":6,"heptagon":7,"octagon":8,"decagon":10,"dodecagon":12,"pentagram":5,"star polygon":5,"hexagram":6,"rounded polygon":7,"gear outline (2d)":24}[name]
        shape = regular(sides, .45 if name in {"star polygon","hexagram","gear outline (2d)"} else None)
        if name == "pentagram":
            outer = [(width/2*math.cos(-math.pi/2+i*2*math.pi/5), height/2*math.sin(-math.pi/2+i*2*math.pi/5)) for i in (0,2,4,1,3)]
            shape = polygon(outer)
        if name == "hexagram": shape = '<path d="M390 145 490 315H290Z M290 165H490L390 335Z"/>'
        if name == "rounded polygon": shape = parametric(7.0)
        if name == "irregular polygon": shape = polygon([(-18,-12),(-7,-17),(18,-10),(13,5),(7,18),(-12,15),(-20,3)])
    elif name in {"rhombus", "parallelogram", "isosceles trapezoid", "right trapezoid", "kite", "trapezoid"}:
        shapes = {
            "rhombus": [(-20,0),(0,-16),(20,0),(0,16)], "parallelogram": [(-20,16),(-10,-16),(20,-16),(10,16)],
            "isosceles trapezoid": [(-15,-16),(15,-16),(20,16),(-20,16)], "right trapezoid": [(-20,-16),(10,-16),(20,16),(-20,16)],
            "kite": [(0,-16),(18,0),(0,16),(-12,0)], "trapezoid": [(-16,16),(-10,-16),(10,-16),(16,16)],
        }
        shape = polygon(shapes[name])
    elif name in {"greek cross", "latin cross", "chevron", "arrow"}:
        shapes = {
            "greek cross": [(-6,-18),(6,-18),(6,-6),(18,-6),(18,6),(6,6),(6,18),(-6,18),(-6,6),(-18,6),(-18,-6),(-6,-6)],
            "latin cross": [(-5,-18),(5,-18),(5,2),(15,2),(15,10),(5,10),(5,18),(-5,18),(-5,10),(-15,10),(-15,2),(-5,2)],
            "chevron": [(-20,-12),(0,2),(20,-12),(20,0),(0,16),(-20,0)], "arrow": [(-20,-5),(5,-5),(5,-14),(20,0),(5,14),(5,5),(-20,5)],
        }
        shape = polygon(shapes[name])
    elif name in {"heart", "teardrop", "keyhole shape", "double-d"}:
        shapes = {"heart": "M390 315 C350 280 275 230 300 180 C320 140 370 150 390 180 C410 150 460 140 480 180 C505 230 430 280 390 315Z", "teardrop": "M390 135 C350 195 300 240 330 285 C355 325 425 325 450 285 C480 240 430 195 390 135Z", "keyhole shape": "M390 145a55 55 0 1 0 0 110a55 55 0 1 0 0-110 M365 240h50v90h-50z", "double-d": "M335 145 A95 95 0 0 0 335 335 H390 V145Z M445 145 A95 95 0 0 1 445 335 H390 V145Z"}
        shape = f'<path d="{shapes[name]}" fill-rule="evenodd"/>'
    elif name in {"superellipse", "squircle", "scalloped circle", "lobed shape", "trefoil", "quatrefoil"}:
        lobes = {"trefoil":3,"quatrefoil":4,"lobed shape":6,"scalloped circle":16}.get(name,1)
        shape = parametric(2.5 if name == "superellipse" else 4 if name == "squircle" else 0, lobes, name == "scalloped circle")
    elif name in {"reuleaux triangle", "arbelos", "salinon"}:
        shapes = {"reuleaux triangle": "M390 140 Q500 240 390 340 Q280 240 390 140Z", "arbelos": "M285 300 A105 105 0 0 1 495 300 M337 300 A53 53 0 0 1 443 300 M390 300 A53 53 0 0 0 285 300", "salinon": "M280 300 A110 110 0 0 1 390 300 A110 110 0 0 1 500 300 A55 55 0 0 0 390 300 A55 55 0 0 0 280 300Z"}
        shape = f'<path d="{shapes[name]}"/>'
    else:
        sides = 5 + sum(ord(ch) for ch in name) % 5
        shape = regular(sides)
    dimension_text = " · ".join(
        f'{d["label"]} {d["value"]} {"mm" if d["unit"] == "mm" else "°" if d["unit"] == "deg" else "items" if d["unit"] == "count" else ""}'.strip()
        for d in entry["sampleDims"]
    )
    half_w, half_h = width * scale / 2, height * scale / 2
    dim_y, dim_x = cy + half_h + 16, cx + half_w + 18
    label_y = dim_y + 26
    return (f'<g fill="{PALE}" stroke="{BLUE}" stroke-width="5" stroke-linejoin="round">{shape}</g>'
            f'{line(round(cx-half_w),round(dim_y),round(cx+half_w),round(dim_y),ORANGE,3)}{line(round(cx-half_w),round(dim_y-7),round(cx-half_w),round(dim_y+7),ORANGE,3)}{line(round(cx+half_w),round(dim_y-7),round(cx+half_w),round(dim_y+7),ORANGE,3)}'
            f'{line(round(dim_x),round(cy-half_h),round(dim_x),round(cy+half_h),ORANGE,3)}{line(round(dim_x-7),round(cy-half_h),round(dim_x+7),round(cy-half_h),ORANGE,3)}{line(round(dim_x-7),round(cy+half_h),round(dim_x+7),round(cy+half_h),ORANGE,3)}'
            f'<text x="390" y="{label_y:g}" text-anchor="middle" class="dim">{esc(dimension_text)}</text>')


def texture_markup(entry: dict) -> str:
    """Draw a term-specific surface sample; pitch and relief drive motif scale."""
    name = entry["name"].casefold()
    values = {d["label"].casefold(): float(d["value"]) for d in entry.get("sampleDims", [])}
    pitch = max(2.0, values.get("feature pitch", values.get("spacing", 5.0)))
    relief = max(0.1, values.get("relief height", values.get("groove depth", values.get("cut depth", 0.8))))
    step = max(8, min(26, round(pitch * 3.25)))
    amp = max(2.0, min(8.0, relief * 4.0))
    clip_id = f"texture-{re.sub(r'[^a-z0-9-]', '-', entry['id'].casefold())}"
    surface = (f'<path d="M290 185 420 150 500 190 370 225z" fill="#d9dde1" stroke="{BLUE}" stroke-width="4"/>'
               f'<path d="M290 185v125l80 42V225z M370 225l130-35v125l-130 42z" fill="#c9cdd2" stroke="{BLUE}" stroke-width="4"/>')
    marks: list[str] = []
    # Work in the top face's projected plane and clip every motif to the panel.
    clip = f'<defs><clipPath id="{clip_id}"><path d="M290 185 420 150 500 190 370 225z"/></clipPath></defs>'
    group_open = f'<g clip-path="url(#{clip_id})">'

    if entry["id"] in {"emboss", "deboss", "engrave"}:
        if entry["id"] == "emboss":
            marks.append(f'<path d="M350 202l35-26 35 26v12h-70z" fill="#fff1e7" stroke="{ORANGE}" stroke-width="3"/><path d="M359 201l26-18 26 18" fill="none" stroke="white" stroke-width="3"/>')
        elif entry["id"] == "deboss":
            marks.append(f'<path d="M350 202l35-26 35 26v12h-70z" fill="#89939e" stroke="{BLUE}" stroke-width="3"/><path d="M359 204l26-18 26 18" fill="none" stroke="#f5f6f7" stroke-width="2"/>')
        else:
            marks.append(f'<path d="M350 204l35-27 35 27M364 197v16m42-16v16" fill="none" stroke="{ORANGE}" stroke-width="{max(2, amp/2):g}" stroke-linejoin="round"/>')
    elif entry["id"] in {"straight-knurl", "diagonal-knurl", "diamond-knurl"}:
        slope = -0.55 if entry["id"] == "diagonal-knurl" else 0.0
        for offset in range(-120, 240, step):
            if entry["id"] == "diamond-knurl":
                marks.append(f'<path d="M{290+offset} 150l110 95 M{290+offset+step//2} 150l110 95 M{290+offset} 250l110-95 M{290+offset+step//2} 250l110-95" fill="none" stroke="{ORANGE}" stroke-width="{max(1.5,amp/2):g}"/>')
            else:
                marks.append(f'<path d="M{300+offset} 150l{round(slope*85)} 95" fill="none" stroke="{ORANGE}" stroke-width="{max(2,amp/2):g}"/>')
    elif entry["id"] in {"fluting", "reeding", "ribbed-texture", "anti-slip-ribs", "corrugation", "line-texture", "brushed-texture"}:
        for i, x in enumerate(range(285, 515, step)):
            if entry["id"] == "corrugation":
                marks.append(f'<path d="M{x} 173q{step/2} {-amp} {step} 0t{step} 0" fill="none" stroke="{ORANGE}" stroke-width="{max(2,amp/1.8):g}"/>')
            elif entry["id"] in {"fluting", "reeding"}:
                color = "#8f99a3" if entry["id"] == "fluting" else ORANGE
                marks.append(f'<path d="M{x} 155q{-step/2} 28 0 56t0 56" fill="none" stroke="{color}" stroke-width="{max(2,amp/2):g}"/><path d="M{x+2} 155q{step/2} 28 0 56t0 56" fill="none" stroke="{("#f9fafb" if entry["id"] == "fluting" else "#ffd2b2")}" stroke-width="2"/>')
            else:
                y1 = 150 if i % 2 == 0 else 154
                marks.append(f'<path d="M{x} {y1}v92" stroke="{ORANGE}" stroke-width="{max(2,amp):g}" opacity=".85"/>')
    elif entry["id"] in {"stippling", "dimpled-texture", "bead-blast-texture", "edm-texture", "hammered-texture", "leather-grain", "hobnail-texture"}:
        for row, y in enumerate(range(158, 226, step)):
            for col, x in enumerate(range(300, 505, step)):
                dx = ((row * 7 + col * 11) % 7) - 3
                dy = ((row * 13 + col * 3) % 7) - 3
                cx, cy = x + dx, y + dy
                if entry["id"] == "dimpled-texture":
                    marks.append(f'<circle cx="{cx}" cy="{cy}" r="{max(3,step*.28):.1f}" fill="#87919b"/><path d="M{cx-step*.18:.1f} {cy-step*.1:.1f}q{step*.18:.1f} {-step*.22:.1f} {step*.38:.1f} 0" fill="none" stroke="#fff" stroke-width="1.4"/>')
                elif entry["id"] == "hobnail-texture":
                    marks.append(f'<circle cx="{cx}" cy="{cy}" r="{max(3,step*.28):.1f}" fill="#ffe1ca" stroke="{ORANGE}" stroke-width="1.8"/><circle cx="{cx-step*.08:.1f}" cy="{cy-step*.08:.1f}" r="1.7" fill="white"/>')
                elif entry["id"] == "hammered-texture":
                    rx, ry = 3 + (row*3+col*5)%5, 2 + (row*7+col*2)%4
                    marks.append(f'<ellipse cx="{cx}" cy="{cy}" rx="{rx}" ry="{ry}" fill="#aeb5bd" stroke="#f4f5f6" stroke-width="1.3"/>')
                elif entry["id"] == "leather-grain":
                    marks.append(f'<path d="M{cx-4} {cy-2}q4-5 8 0t8 0m-12 5q3-3 6 0" fill="none" stroke="{ORANGE}" stroke-width="1.5" opacity=".8"/>')
                elif entry["id"] == "edm-texture":
                    marks.append(f'<path d="M{cx-4} {cy}q2-5 5-1t5-1" fill="none" stroke="#737d87" stroke-width="2"/>')
                else:
                    radius = 1.2 if entry["id"] == "bead-blast-texture" else 2.0
                    marks.append(f'<circle cx="{cx}" cy="{cy}" r="{radius}" fill="{ORANGE}" opacity=".8"/>')
    elif entry["id"] == "wood-grain-texture":
        for i, y in enumerate(range(157, 230, max(8, step-3))):
            wobble = (i % 3) * 3
            marks.append(f'<path d="M285 {y}q25 {-5-wobble} 50 0t50 0t50 0t50 0" fill="none" stroke="{ORANGE}" stroke-width="2"/><path d="M335 {y+5}q20 3 40 0t40 0" fill="none" stroke="#8e6548" stroke-width="1.4"/>')
    elif entry["id"] == "perforation":
        for row, y in enumerate(range(158, 230, step)):
            for x in range(300 + (row%2)*step//2, 510, step):
                marks.append(f'<circle cx="{x}" cy="{y}" r="{max(3,step*.23):.1f}" fill="#68737f" stroke="white" stroke-width="1.8"/><path d="M{x-3} {y-2}q3-3 6 0" stroke="#fff" stroke-width="1.2" fill="none"/>')
    elif entry["id"] == "honeycomb-texture":
        for row, y in enumerate(range(155, 230, step)):
            for x in range(295+(row%2)*step//2, 510, step):
                r=step*.42
                marks.append(f'<path d="M{x-r/2} {y-r*.86}l{r/2} {-r*.28} {r/2} {r*.28}v{r*.56}l{-r/2} {r*.28} {-r/2} {-r*.28}z" fill="none" stroke="{ORANGE}" stroke-width="2"/>')
    elif entry["id"] == "checker-plate":
        for row, y in enumerate(range(158, 226, step)):
            for col, x in enumerate(range(300+(row%2)*step//2, 510, step)):
                marks.append(f'<path d="M{x} {y-amp}l{step*.38:.1f} {amp} {-step*.38:.1f} {amp} {-step*.38:.1f} {-amp} {step*.38:.1f} {-amp}z" fill="#ffe1ca" stroke="{ORANGE}" stroke-width="1.7"/>')
    elif entry["id"] == "guilloche":
        for i in range(6):
            y=158+i*12
            marks.append(f'<path d="M280 {y}q28-18 56 0t56 0t56 0t56 0 M280 {y+8}q28 18 56 0t56 0t56 0t56 0" fill="none" stroke="{ORANGE}" stroke-width="1.6"/>')
    elif entry["id"] == "basket-weave":
        for row, y in enumerate(range(158, 230, step)):
            for col, x in enumerate(range(295, 510, step)):
                over = (row+col)%2 == 0
                marks.append(f'<path d="M{x} {y}h{step*.72:.1f}v{step*.32:.1f}h{-step*.72:.1f}z" fill="{"#ffe1ca" if over else "#aeb7c0"}" stroke="{ORANGE}" stroke-width="1.4"/>')
    elif entry["id"] == "waffle-texture":
        for y in range(157, 230, step):
            for x in range(295, 510, step):
                marks.append(f'<rect x="{x}" y="{y}" width="{step*.72:.1f}" height="{step*.62:.1f}" rx="2" fill="#adb6bf" stroke="{ORANGE}" stroke-width="1.6"/><path d="M{x+2} {y+2}h{step*.5:.1f}v{step*.4:.1f}" fill="none" stroke="#f8fafb" stroke-width="1.5"/>')
    elif entry["id"] == "voronoi-texture":
        cells = [(300,165,327,158,338,174,321,188),(338,174,365,158,374,178,354,193),(374,178,398,158,416,172,401,192),(416,172,448,160,457,183,435,197),(457,183,492,174,500,195,472,207),(300,165,321,188,310,210,290,195),(321,188,338,174,354,193,342,216),(354,193,374,178,401,192,385,216),(401,192,416,172,435,197,421,220),(435,197,457,183,472,207,451,225),(310,210,342,216,330,238,300,225),(342,216,354,193,385,216,375,239),(385,216,401,192,421,220,405,239),(421,220,435,197,451,225,440,242),(451,225,472,207,500,220,478,238)]
        for i, pts in enumerate(cells):
            points = " ".join(f"{pts[j]} {pts[j+1]}" for j in range(0,len(pts),2))
            marks.append(f'<polygon points="{points}" fill="{"#ffe1ca" if i%3==0 else "none"}" stroke="{ORANGE}" stroke-width="2"/>')
    elif entry["id"] == "ripple-texture":
        for i in range(8):
            y=154+i*10
            marks.append(f'<path d="M280 {y}q18-8 36 0t36 0t36 0t36 0t36 0t36 0" fill="none" stroke="{ORANGE}" stroke-width="{max(1.5,amp/2):g}"/>')
    elif entry["id"] == "faceted-texture":
        for row, y in enumerate(range(155, 225, step)):
            for col, x in enumerate(range(295, 510, step)):
                marks.append(f'<path d="M{x} {y}l{step} 0 {-step/2} {step}z M{x+step} {y}l0 {step} {-step/2} {-step}z" fill="{"#f1f2f3" if (row+col)%2 else "#b9c0c7"}" stroke="{ORANGE}" stroke-width="1.4"/>')
    elif entry["id"] == "pyramid-texture":
        for row, y in enumerate(range(160, 225, step)):
            for x in range(300+(row%2)*step//2, 510, step):
                r=step*.42
                marks.append(f'<path d="M{x-r} {y}l{r} {-r*.55} {r} {r*.55} {-r} {r*.55}z" fill="#ffd8bd" stroke="{ORANGE}" stroke-width="1.5"/><path d="M{x} {y}v{r*.55}l{r} {-r*.55}" fill="none" stroke="white" stroke-width="1.2"/>')
    elif entry["id"] == "scale-texture":
        for row,y in enumerate(range(160,235,step)):
            for x in range(290+(row%2)*step//2,510,step):
                marks.append(f'<path d="M{x-step*.45:.1f} {y}q{step*.45:.1f} {-step*.75:.1f} {step*.9:.1f} 0v{step*.32:.1f}q{-step*.45:.1f} {-step*.62:.1f} {-step*.9:.1f} 0z" fill="#ffe1ca" stroke="{ORANGE}" stroke-width="1.7"/>')
    elif entry["id"] == "sunburst":
        for i in range(24):
            a=2*math.pi*i/24
            x1,y1=390+10*math.cos(a),185+5*math.sin(a)
            x2,y2=390+120*math.cos(a),185+45*math.sin(a)
            marks.append(f'<path d="M{x1:.1f} {y1:.1f}L{x2:.1f} {y2:.1f}" stroke="{ORANGE}" stroke-width="2"/>')
    elif entry["id"] == "concentric-rings":
        marks.extend(f'<ellipse cx="390" cy="185" rx="{r}" ry="{r*.28:.1f}" fill="none" stroke="{ORANGE}" stroke-width="{max(1.5,amp/2):g}"/>' for r in range(10,125,step))
    return surface + clip + group_open + "".join(marks) + "</g>"


def pattern_markup(entry: dict) -> str:
    """Show the repeated unit and spacing of common pattern families."""
    name = entry["name"].casefold()
    out = []
    for row in range(5):
        for col in range(6):
            x, y = 312 + col * 28, 190 + row * 28
            if "bolt circle" in name or "radial" in name or "rotational" in name:
                a = 2 * math.pi * (row * 6 + col) / 30
                x, y = 390 + 86 * math.cos(a), 245 + 70 * math.sin(a)
            elif "stagger" in name or "brick" in name:
                x += (row % 2) * 14
            elif "hex" in name or "honeycomb" in name:
                x += (row % 2) * 14
                out.append(f'<path d="M{x} {y-8}l7-4 7 4v8l-7 4-7-4z" fill="{PALE}" stroke="{ORANGE}" stroke-width="3"/>')
                continue
            elif "spiral" in name:
                t = (row * 6 + col) / 30 * math.pi * 5
                r = 7 + (row * 6 + col) * 2.7
                x, y = 390 + r * math.cos(t), 245 + r * .72 * math.sin(t)
            elif "triangle" in name:
                x += (row % 2) * 14
            elif "diamond" in name:
                out.append(f'<path d="M{x} {y-9}l9 9-9 9-9-9z" fill="{PALE}" stroke="{ORANGE}" stroke-width="3"/>')
                continue
            elif "slot" in name:
                out.append(f'<rect x="{x-10}" y="{y-4}" width="20" height="8" rx="4" fill="{PALE}" stroke="{ORANGE}" stroke-width="3"/>')
                continue
            elif "checker" in name and (row + col) % 2:
                out.append(f'<rect x="{x-8}" y="{y-8}" width="16" height="16" fill="{ORANGE}"/>')
                continue
            elif "chevron" in name or "herringbone" in name:
                out.append(f'<path d="M{x-10} {y-8}l10 8-10 8m10-16 10 8-10 8" fill="none" stroke="{ORANGE}" stroke-width="3"/>')
                continue
            out.append(f'<circle cx="{x}" cy="{y}" r="7" fill="{ORANGE}"/>')
    if "concentric" in name:
        out = [f'<ellipse cx="390" cy="245" rx="{r}" ry="{r*.65}" fill="none" stroke="{ORANGE}" stroke-width="3"/>' for r in (20, 38, 56, 74, 92)]
    return f'<rect x="286" y="158" width="208" height="174" rx="12" fill="#f8fafb" stroke="{BLUE}" stroke-width="4"/>' + "".join(out)


def fastener_markup(entry: dict) -> str:
    """Schematic fastener silhouette; dimensions remain illustrative samples."""
    name = entry["name"].casefold()
    if "washer" in name or "ring" in name or "clip" in name:
        outer = '<ellipse cx="390" cy="245" rx="82" ry="48" fill="#c9cdd2" stroke="{b}" stroke-width="5"/>'.format(b=BLUE)
        inner = '<ellipse cx="390" cy="245" rx="36" ry="20" fill="white" stroke="{b}" stroke-width="4"/>'.format(b=BLUE)
        if "split" in name or "spring" in name or "wave" in name:
            outer += f'<path d="M315 223q20-18 40-8t40 0t40 0t40 10" fill="none" stroke="{ORANGE}" stroke-width="7"/>'
        return outer + inner
    if "nut" in name:
        return f'<path d="M330 205l60-28 60 28v76l-60 28-60-28z" fill="#c9cdd2" stroke="{BLUE}" stroke-width="5"/><path d="M365 222l25-12 25 12v40l-25 12-25-12z" fill="white" stroke="{ORANGE}" stroke-width="4"/><path d="M390 210v62" stroke="{BLUE}" stroke-width="3" stroke-dasharray="5 5"/>'
    head = '<path d="M350 205h80v26h-80z" fill="#c9cdd2" stroke="{b}" stroke-width="4"/>'.format(b=BLUE)
    if any(k in name for k in ("button", "round", "pan", "truss", "oval", "eye")):
        head = f'<path d="M350 222q0-38 40-38t40 38z" fill="#c9cdd2" stroke="{BLUE}" stroke-width="4"/>'
    elif "flat-head" in name:
        head = f'<path d="M350 202h80l-20 28h-40z" fill="#c9cdd2" stroke="{BLUE}" stroke-width="4"/>'
    shaft = f'<path d="M372 226v112h36V226" fill="#c9cdd2" stroke="{BLUE}" stroke-width="4"/>'
    threads = []
    if "pin" not in name and "eye" not in name:
        for y in range(240, 330, 13):
            threads.append(f'<path d="M372 {y}l36 9" stroke="{ORANGE}" stroke-width="4"/>')
    drive = f'<path d="M380 200h20v5h-20z" fill="{ORANGE}"/>' if "slotted" in name else f'<path d="M386 193h8v17h-8z M382 197h16v8h-16z" fill="{ORANGE}"/>'
    return shaft + head + "".join(threads) + drive


def joinery_markup(entry: dict) -> str:
    """Exploded two-board joinery sketch with a joint-specific centre profile."""
    name = entry["name"].casefold()
    left = f'<path d="M285 190h92v62h-92z M285 252h92v62h-92z" fill="#c9cdd2" stroke="{BLUE}" stroke-width="4"/>'
    right = f'<path d="M403 190h92v62h-92z M403 252h92v62h-92z" fill="#7c9cbf" stroke="{BLUE}" stroke-width="4"/>'
    if "dovetail" in name:
        joint = f'<path d="M374 205h20l-8 18h-4l12 32h-20l-12-32h4z" fill="{ORANGE}" stroke="{BLUE}" stroke-width="3"/>'
    elif "mortise" in name or "tenon" in name or "bridle" in name:
        joint = f'<path d="M374 222h34v24h-34z M384 202h14v66h-14z" fill="{ORANGE}" stroke="{BLUE}" stroke-width="3"/>'
    elif "lap" in name or "rabbet" in name or "dado" in name:
        joint = f'<path d="M367 232h66v28h-66z" fill="{ORANGE}" stroke="{BLUE}" stroke-width="3"/>'
    elif "dowel" in name or "biscuit" in name:
        joint = f'<ellipse cx="390" cy="242" rx="13" ry="26" fill="{ORANGE}" stroke="{BLUE}" stroke-width="3"/>'
    elif "miter" in name or "scarf" in name:
        joint = f'<path d="M370 190l40 62h-25l-40-62z" fill="{ORANGE}" stroke="{BLUE}" stroke-width="3"/>'
    elif "tongue" in name or "groove" in name:
        joint = f'<path d="M370 224h26v25h-26z M398 216h20v41h-20z" fill="{ORANGE}" stroke="{BLUE}" stroke-width="3"/>'
    elif "box" in name or "finger" in name:
        joint = f'<path d="M372 205h12v25h12v-25h12v50h-12v-18h-12v18h-12z" fill="{ORANGE}" stroke="{BLUE}" stroke-width="3"/>'
    else:
        joint = f'<path d="M374 220h32v44h-32z" fill="{ORANGE}" stroke="{BLUE}" stroke-width="3"/>'
    return left + right + joint


def drafting_markup(entry: dict) -> str:
    """Readable black-line drafting/topology sketch for non-solid terms."""
    override = drafting_override(entry)
    if override is not None:
        return override
    name, category = entry["name"].casefold(), entry["category"]
    if category == "dimension-gdt":
        symbols = {
            "flatness":"▱", "diameter-symbol":"⌀", "radius-symbol":"R", "controlled-radius":"CR", "spherical-diameter":"S⌀", "spherical-radius":"SR",
            "square-symbol":"□", "counterbore-symbol":"⌴", "countersink-symbol":"⌵", "depth-symbol":"↧", "arc-length":"⌒", "slope-symbol":"∠",
            "conical-taper-symbol":"⌲", "chamfer-callout":"C", "thread-callout":"M", "reference-dimension":"( )", "basic-dimension":"□",
            "plus-minus-tolerance":"±", "limit-dimension":"MAX / MIN", "datum-feature":"A", "feature-control-frame":"⌖", "straightness":"—",
            "circularity":"○", "cylindricity":"⌭", "profile-of-a-line":"⌒", "profile-of-a-surface":"⌓", "perpendicularity":"⊥",
            "angularity":"∠", "parallelism":"∥", "position":"⌖", "concentricity":"◎", "symmetry":"⌯", "circular-runout":"↗",
            "total-runout":"↗↗", "maximum-material-condition":"Ⓜ", "least-material-condition":"Ⓛ", "surface-roughness":"⌁",
            "linear-dimension":"↔", "angular-dimension":"°", "ordinate-dimension":"X / Y"
        }
        symbol = esc(symbols.get(entry["id"], "⌔"))
        if entry["id"] == "feature-control-frame":
            return f'<rect x="285" y="205" width="210" height="78" fill="white" stroke="{BLUE}" stroke-width="4"/><path d="M355 205v78m70-78v78" stroke="{BLUE}" stroke-width="3"/><text x="320" y="257" class="dim" text-anchor="middle">⌖</text><text x="390" y="257" class="dim" text-anchor="middle">⌀0.1</text><text x="460" y="257" class="dim" text-anchor="middle">A</text><path d="M390 285v28" stroke="{ORANGE}" stroke-width="3"/>'
        if entry["id"] == "datum-feature":
            return f'<path d="M320 270h90l-20 35h-50z" fill="white" stroke="{BLUE}" stroke-width="4"/><path d="M365 270V200" stroke="{ORANGE}" stroke-width="4"/><rect x="345" y="175" width="40" height="28" fill="white" stroke="{ORANGE}" stroke-width="3"/><text x="365" y="197" class="dim" text-anchor="middle">A</text>'
        if entry["id"] in {"linear-dimension", "ordinate-dimension", "arc-length", "angular-dimension", "slope-symbol"}:
            if entry["id"] == "angular-dimension":
                return f'<path d="M315 290h150m-75 0V185" stroke="{BLUE}" stroke-width="4"/><path d="M365 290A50 50 0 0 1 390 240" fill="none" stroke="{ORANGE}" stroke-width="4"/><text x="410" y="270" class="dim">45°</text>'
            if entry["id"] == "ordinate-dimension":
                return f'<path d="M330 300V190m0 110h155" stroke="{BLUE}" stroke-width="4"/><circle cx="390" cy="245" r="8" fill="{ORANGE}"/><path d="M390 245V205h70m-70 40h-35v45" fill="none" stroke="{ORANGE}" stroke-width="3"/><text x="465" y="210" class="dim">X</text><text x="350" y="300" class="dim">Y</text>'
            if entry["id"] == "arc-length":
                return f'<path d="M320 285A90 90 0 0 1 460 220" fill="none" stroke="{BLUE}" stroke-width="5"/><path d="M320 305H460" stroke="{ORANGE}" stroke-width="3" marker-start="url(#dim-arrow)" marker-end="url(#arrow)"/><text x="390" y="330" class="dim" text-anchor="middle">⌒ L</text>'
            if entry["id"] == "slope-symbol":
                return f'<path d="M320 285h140l-65-75z" fill="#dce2e8" stroke="{BLUE}" stroke-width="4"/><text x="390" y="265" class="dim" text-anchor="middle">1 : 4</text><path d="M390 210v75" stroke="{ORANGE}" stroke-width="2" stroke-dasharray="5 4"/>'
            return f'<path d="M320 280h140m-140-12v24m140-24v24" stroke="{BLUE}" stroke-width="3"/><path d="M325 280h130" stroke="{ORANGE}" stroke-width="2" marker-start="url(#dim-arrow)" marker-end="url(#arrow)"/><text x="390" y="260" class="dim" text-anchor="middle">40</text>'
        if entry["id"] in {"counterbore-symbol", "countersink-symbol", "depth-symbol", "chamfer-callout", "thread-callout"}:
            profiles = {
                "counterbore-symbol": '<path d="M330 185v35h120v-35m-100 35v90h80v-90"/>',
                "countersink-symbol": '<path d="M325 185l35 35v90h60v-90l35-35"/>',
                "depth-symbol": '<path d="M335 185v100h110m-85-75h60"/>',
                "chamfer-callout": '<path d="M330 285V205h100l25 25v55z"/><path d="M430 205v25h25"/>',
                "thread-callout": '<path d="M330 205h120v80H330z M340 218l25 15-25 15 25 15-25 15"/>'
            }
            callout = {"counterbore-symbol":"⌀20⌴8", "countersink-symbol":"⌀20⌵90°", "depth-symbol":"12 deep", "chamfer-callout":"2 × 45°", "thread-callout":"M10 × 1.5"}[entry["id"]]
            return f'<g fill="none" stroke="{BLUE}" stroke-width="4">{profiles[entry["id"]]}</g><path d="M360 180L430 150" stroke="{ORANGE}" stroke-width="3"/><text x="430" y="145" class="dim">{esc(callout)}</text>'
        if entry["id"] in {"reference-dimension", "basic-dimension", "plus-minus-tolerance", "limit-dimension"}:
            text_value = {"reference-dimension":"(40)", "basic-dimension":"40", "plus-minus-tolerance":"40 ±0.1", "limit-dimension":"40.1 / 39.9"}[entry["id"]]
            rect = '<rect x="315" y="205" width="150" height="72" fill="white" stroke="{stroke}" stroke-width="4"/>'.format(stroke=ORANGE) if entry["id"] == "basic-dimension" else f'<path d="M315 277h150" stroke="{BLUE}" stroke-width="3"/>'
            return f'{rect}<text x="390" y="255" class="dim" text-anchor="middle">{esc(text_value)}</text>'
        if entry["id"] == "surface-roughness":
            return f'<path d="M340 285l45-80 38 55 38-48" fill="none" stroke="{BLUE}" stroke-width="5"/><path d="M355 190l28-20 30 24" fill="none" stroke="{ORANGE}" stroke-width="4"/><text x="420" y="175" class="dim">Ra 1.6</text>'
        if entry["id"] == "maximum-material-condition" or entry["id"] == "least-material-condition":
            return f'<path d="M320 285h140v-80H320z" fill="white" stroke="{BLUE}" stroke-width="4"/><text x="390" y="255" class="dim" text-anchor="middle">⌖ ⌀0.2 {symbol}</text><path d="M390 285v32" stroke="{ORANGE}" stroke-width="3"/>'
        if "frame" in name:
            return f'<rect x="285" y="207" width="210" height="76" fill="white" stroke="{BLUE}" stroke-width="4"/><path d="M355 207v76m70-76v76" stroke="{BLUE}" stroke-width="3"/><text x="320" y="255" class="dim">{symbol}</text><text x="390" y="255" class="dim">0.1</text><text x="460" y="255" class="dim">A</text>'
        return f'<path d="M315 285h150v-80h-150z" fill="white" stroke="{BLUE}" stroke-width="4"/><text x="390" y="263" text-anchor="middle" font-size="58" font-weight="700" fill="{ORANGE}">{symbol}</text>{line(330,310,450,310,BLUE,3)}'
    if category == "view":
        views = {
            "isometric-view": f'<path d="M390 165l82 42v93l-82 42-82-42v-93z M390 165v93m82-51-82 51-82-51m82 51v93" fill="#dce2e8" stroke="{BLUE}" stroke-width="4"/><path d="M290 335h200" stroke="{ORANGE}" stroke-width="3"/>',
            "dimetric-view": f'<path d="M390 170l78 38v100l-78 38-78-38v-100z M390 170v100m78-62-78 62-78-62m78 62v100" fill="#dce2e8" stroke="{BLUE}" stroke-width="4"/><path d="M322 190l68-20 78 38" fill="none" stroke="{ORANGE}" stroke-width="4"/>',
            "trimetric-view": f'<path d="M390 170l88 47v92l-88 37-82-46v-92z M390 170v92m88-45-88 45-82-46m82 46v92" fill="#dce2e8" stroke="{BLUE}" stroke-width="4"/><path d="M308 216l82 46 88-45" fill="none" stroke="{ORANGE}" stroke-width="3"/>',
            "perspective-view": f'<path d="M330 205l120 20v95l-120-25z M330 205l45-42 120 20-45 42m-120-20 45-42v95m75-53 45-42v95" fill="#dce2e8" stroke="{BLUE}" stroke-width="4"/><circle cx="510" cy="215" r="6" fill="{ORANGE}"/><path d="M510 215L450 225m60-10L450 320" stroke="{ORANGE}" stroke-width="2" stroke-dasharray="5 5"/>',
            "orthographic-view": f'<path d="M335 175h110v65H335z M335 255h110v65H335z M465 255h55v65h-55z" fill="#dce2e8" stroke="{BLUE}" stroke-width="4"/><path d="M390 175v65m-55 47h110m-55-12v25" stroke="{ORANGE}" stroke-width="3"/>',
            "front-view": f'<path d="M330 190h120v120H330z M360 190v120m60-120v120M330 230h120m-120 40h120" fill="#dce2e8" stroke="{BLUE}" stroke-width="4"/><path d="M330 190h120" stroke="{ORANGE}" stroke-width="6"/>',
            "top-view": f'<path d="M315 190l75-30 75 30-75 30z M315 190v90l75 35v-95z M390 220v95l75-35v-90" fill="#dce2e8" stroke="{BLUE}" stroke-width="4"/><path d="M315 190l75 30 75-30m-75 30v95" fill="none" stroke="{ORANGE}" stroke-width="4"/>',
            "right-side-view": f'<path d="M335 190h110v120H335z M365 190v120m50-120v120" fill="#dce2e8" stroke="{BLUE}" stroke-width="4"/><path d="M335 250h110" stroke="{ORANGE}" stroke-width="4"/>',
            "rear-view": f'<path d="M325 190h130v120H325z M345 210h90v80h-90z" fill="#dce2e8" fill-rule="evenodd" stroke="{BLUE}" stroke-width="4"/><path d="M345 210v80m90-80v80m-90-40h90" stroke="{ORANGE}" stroke-width="3"/>',
            "bottom-view": f'<path d="M315 190h150v110H315z M340 215h100v60H340z" fill="#dce2e8" fill-rule="evenodd" stroke="{BLUE}" stroke-width="4"/><path d="M315 190h150" stroke="{ORANGE}" stroke-width="5"/>',
            "auxiliary-view": f'<path d="M315 285l55-95h105l-55 95z" fill="#dce2e8" stroke="{BLUE}" stroke-width="4"/><path d="M340 275l42-72h75l-42 72z" fill="none" stroke="{ORANGE}" stroke-width="3"/><path d="M315 300l-20 30m185-140 22-35" stroke="{ORANGE}" stroke-width="3" stroke-dasharray="7 5"/>',
            "section-view": f'<path d="M320 190h140v120H320z" fill="#dce2e8" stroke="{BLUE}" stroke-width="4"/><path d="M390 190v120" stroke="{ORANGE}" stroke-width="4" stroke-dasharray="8 5"/><path d="M330 200l20 20m-20 5 20 20m-20 5 20 20m-20 5 20 20m80-95 20 20m-20 5 20 20m-20 5 20 20m-20 5 20 20" stroke="{ORANGE}" stroke-width="2"/>',
            "full-section": f'<path d="M320 190h140v120H320z" fill="#dce2e8" stroke="{BLUE}" stroke-width="4"/><path d="M320 190l20 20m-20 5 20 20m-20 5 20 20m-20 5 20 20m-20 5 20 20m85-115 20 20m-20 5 20 20m-20 5 20 20m-20 5 20 20m-20 5 20 20" stroke="{ORANGE}" stroke-width="2"/><path d="M390 178v145" stroke="{BLUE}" stroke-dasharray="8 6" stroke-width="3"/>',
            "half-section": f'<path d="M320 190h140v120H320z" fill="#dce2e8" stroke="{BLUE}" stroke-width="4"/><path d="M390 190v120" stroke="{BLUE}" stroke-width="3"/><path d="M330 200l20 20m-20 5 20 20m-20 5 20 20m-20 5 20 20" stroke="{ORANGE}" stroke-width="2"/>',
            "offset-section": f'<path d="M320 190h140v120H320z" fill="#dce2e8" stroke="{BLUE}" stroke-width="4"/><path d="M350 180v40h80v45h-45v43" fill="none" stroke="{ORANGE}" stroke-width="4" stroke-dasharray="7 5"/><path d="M330 200l20 20m-20 5 20 20m-20 5 20 20m70-5 20 20m-20 5 20 20" stroke="{ORANGE}" stroke-width="2"/>',
            "broken-out-section": f'<path d="M320 190h140v120H320z" fill="#dce2e8" stroke="{BLUE}" stroke-width="4"/><path d="M390 190q25 20 0 42t0 42q25 20 0 42" fill="white" stroke="{ORANGE}" stroke-width="4"/><path d="M398 200l18 18m-18 5 18 18m-18 5 18 18" stroke="{ORANGE}" stroke-width="2"/>',
            "revolved-section": f'<path d="M320 210h140v90H320z" fill="#dce2e8" stroke="{BLUE}" stroke-width="4"/><path d="M390 180v150" stroke="{ORANGE}" stroke-width="3" stroke-dasharray="8 5"/><path d="M390 200h45v25h-25v45h-20z" fill="#ffe1ca" stroke="{ORANGE}" stroke-width="3"/>',
            "removed-section": f'<path d="M315 270h90" stroke="{BLUE}" stroke-width="5"/><path d="M350 270v-40a20 20 0 0 1 40 0v40" fill="none" stroke="{BLUE}" stroke-width="4"/><path d="M435 270v-40a20 20 0 0 1 40 0v40" fill="none" stroke="{ORANGE}" stroke-width="4"/><path d="M405 220h30" stroke="{ORANGE}" stroke-width="3" stroke-dasharray="5 5"/>',
            "detail-view": f'<path d="M320 200h135v100H320z M340 220h95v60h-95z" fill="#dce2e8" fill-rule="evenodd" stroke="{BLUE}" stroke-width="4"/><circle cx="390" cy="250" r="48" fill="none" stroke="{ORANGE}" stroke-width="3" stroke-dasharray="6 5"/><path d="M430 215l48-38m-32 55 32-17" stroke="{ORANGE}" stroke-width="3"/>',
            "exploded-view": f'<path d="M335 220l55-28 55 28-55 28z M335 220v42l55 28v-42z M390 248v42l55-28v-42" fill="#c9cdd2" stroke="{BLUE}" stroke-width="3"/><path d="M335 170l55-28 55 28-55 28z M335 170v28m110-28v28m-55 0v28" fill="#ffe1ca" stroke="{ORANGE}" stroke-width="3" stroke-dasharray="5 4"/>',
            "first-angle-projection": f'<path d="M360 225h70v60h-70z M360 150h70v60h-70z M270 225h70v60h-70z" fill="#dce2e8" stroke="{BLUE}" stroke-width="3"/><path d="M395 210v15m-35-60v-15m-90 120h30" stroke="{ORANGE}" stroke-width="3"/>',
            "third-angle-projection": f'<path d="M360 225h70v60h-70z M360 150h70v60h-70z M450 225h70v60h-70z" fill="#dce2e8" stroke="{BLUE}" stroke-width="3"/><path d="M395 210v15m-35-60v-15m90 120h30" stroke="{ORANGE}" stroke-width="3"/>',
            "hidden-line": f'<path d="M320 215h125v90H320z M320 215l45-32h125l-45 32m0 0v90l45-32v-90" fill="#dce2e8" stroke="{BLUE}" stroke-width="4"/><path d="M365 183v90m0-45h80m0-58v90" fill="none" stroke="{ORANGE}" stroke-width="3" stroke-dasharray="7 6"/>',
            "centre-mark": f'<circle cx="390" cy="245" r="55" fill="none" stroke="{BLUE}" stroke-width="4"/>{line(315,245,465,245,ORANGE,3,"10 6")}{line(390,165,390,325,ORANGE,3,"10 6")}',
            "cutting-plane-line": f'<path d="M320 205h140v90H320z" fill="#dce2e8" stroke="{BLUE}" stroke-width="4"/><path d="M345 175v150" stroke="{ORANGE}" stroke-width="4" stroke-dasharray="12 5 2 5"/><path d="M345 175l-10 18h20z M345 325l-10-18h20z" fill="{ORANGE}"/><text x="327" y="170" class="dim">A</text><text x="327" y="350" class="dim">A</text>',
            "break-line": f'<path d="M315 225h55l12 18-12 18h-55m105-36h55l12 18-12 18h-55" fill="none" stroke="{BLUE}" stroke-width="6"/><path d="M375 218l12 25-12 25m20-50 12 25-12 25" fill="none" stroke="{ORANGE}" stroke-width="4"/>'
        }
        if entry["id"] in views:
            return views[entry["id"]]
        if "section" in name:
            return f'<path d="M320 185h140v120H320z M360 185v120" fill="#c9cdd2" stroke="{BLUE}" stroke-width="4"/><path d="M340 195l22 22m-22-2 22 22m-22-2 22 22m-22-2 22 22" stroke="{ORANGE}" stroke-width="3"/>{line(390,170,390,320,ORANGE,3,"8 6")}'
        if "projection" in name or "angle" in name:
            return f'<path d="M320 220h80v65h-80z M430 220h70v65h-70z M400 252h30" fill="#c9cdd2" stroke="{BLUE}" stroke-width="4"/><path d="M370 195l65 0-20-10m20 10-20 10" fill="none" stroke="{ORANGE}" stroke-width="4"/>'
        return f'<path d="M320 210l70-35 70 35v82l-70 35-70-35z M390 175v82m70-47-70 47-70-47m70 47v65" fill="none" stroke="{BLUE}" stroke-width="4"/><circle cx="390" cy="257" r="7" fill="{ORANGE}"/>'
    if category == "continuity":
        diagrams = {
            "positional-continuity": f'<path d="M300 270Q345 270 390 220M390 270Q435 270 480 220" fill="none" stroke="{BLUE}" stroke-width="7"/><circle cx="390" cy="245" r="5" fill="{ORANGE}"/><path d="M390 195v100" stroke="{ORANGE}" stroke-dasharray="5 6"/>',
            "tangent-continuity": f'<path d="M300 275C345 275 350 210 390 210S435 275 480 275" fill="none" stroke="{BLUE}" stroke-width="7"/><path d="M360 240l45-60m-45 60 45 60" stroke="{ORANGE}" stroke-width="3"/>',
            "curvature-continuity": f'<path d="M300 280C355 280 360 205 390 205S425 280 480 280" fill="none" stroke="{BLUE}" stroke-width="7"/><path d="M355 295q35-125 70 0m-90 0q55-145 110 0" fill="none" stroke="{ORANGE}" stroke-width="2"/>',
            "g3-continuity": f'<path d="M300 280C350 280 355 205 390 205S430 280 480 280" fill="none" stroke="{BLUE}" stroke-width="7"/><path d="M335 285C365 285 365 195 390 195S420 285 445 285" fill="none" stroke="{ORANGE}" stroke-width="2" stroke-dasharray="7 5"/>',
            "crease": f'<path d="M300 285L390 205 480 285" fill="none" stroke="{BLUE}" stroke-width="8"/><circle cx="390" cy="205" r="7" fill="{ORANGE}"/>',
            "hard-edge": f'<path d="M315 275l75-85 75 85z" fill="#c9cdd2" stroke="{BLUE}" stroke-width="5"/><path d="M390 190v85" stroke="{ORANGE}" stroke-width="7"/>',
            "soft-edge": f'<path d="M305 280Q340 280 355 235T405 190Q445 190 475 280" fill="none" stroke="{BLUE}" stroke-width="8"/><path d="M390 180v125" stroke="{ORANGE}" stroke-width="2" stroke-dasharray="6 6"/>',
            "blend": f'<path d="M310 285h45q35 0 35-35t35-35h55" fill="none" stroke="{BLUE}" stroke-width="9" stroke-linecap="round"/><path d="M390 185v130" stroke="{ORANGE}" stroke-width="2" stroke-dasharray="6 6"/>',
            "tangent-edge": f'<path d="M300 285Q390 285 390 205Q390 285 480 285" fill="none" stroke="{BLUE}" stroke-width="7"/><circle cx="390" cy="245" r="7" fill="{ORANGE}"/>',
            "zebra-analysis": f'<path d="M300 190h180v110H300z" fill="#dce2e8" stroke="{BLUE}" stroke-width="4"/><path d="M300 202h95q24 0 24 24t24 24h57m-180 12h95q24 0 24 24t24 24h57" fill="none" stroke="{ORANGE}" stroke-width="7"/>',
            "curvature-comb": f'<path d="M300 270C350 270 350 205 390 205S430 270 480 270" fill="none" stroke="{BLUE}" stroke-width="6"/><path d="M315 270v-18m24 9v-38m24 28v-75m24 36v-90m24 83v-55m24 43v-20m24 14v-38m24 29v-64m24 46v-31" stroke="{ORANGE}" stroke-width="3"/>',
            "draft-analysis": f'<path d="M320 300V190h120v110z" fill="#c9cdd2" stroke="{BLUE}" stroke-width="4"/><path d="M320 190l25 0 19 110h-44z" fill="#ffe1ca" stroke="{ORANGE}" stroke-width="3"/><path d="M300 300h165" stroke="{BLUE}" stroke-width="3"/><path d="M320 180h24" stroke="{ORANGE}" stroke-width="3"/>'
        }
        return diagrams.get(entry["id"], f'<path d="M300 280C350 280 350 205 390 205S430 280 480 280" fill="none" stroke="{BLUE}" stroke-width="7"/><path d="M390 175v145" stroke="{ORANGE}" stroke-width="3" stroke-dasharray="6 6"/>')
    # Topology vocabulary uses a dedicated sketch for each geometric entity.
    if category == "topology":
        topology = {
            "vertex": f'<circle cx="390" cy="245" r="13" fill="{ORANGE}" stroke="{BLUE}" stroke-width="3"/>{line(310,245,470,245,BLUE,4)}{line(390,175,390,315,BLUE,4)}',
            "edge": f'<path d="M300 280Q390 175 480 280" fill="none" stroke="{BLUE}" stroke-width="8"/><circle cx="300" cy="280" r="6" fill="{ORANGE}"/><circle cx="480" cy="280" r="6" fill="{ORANGE}"/>',
            "face": f'<path d="M300 275l45-85h100l45 85-45 35H345z" fill="#dce2e8" stroke="{BLUE}" stroke-width="5"/><path d="M300 275h190" stroke="{ORANGE}" stroke-width="4"/>',
            "solid-body": f'<path d="M315 210l75-38 75 38v92l-75 37-75-37z M390 172v93m75-55-75 55-75-55m75 55v72" fill="#c9cdd2" stroke="{BLUE}" stroke-width="4"/>',
            "surface-body": f'<path d="M300 270Q390 155 480 270M300 270Q390 330 480 270M345 220Q390 270 435 220M345 300Q390 250 435 300" fill="none" stroke="{BLUE}" stroke-width="4"/><path d="M300 270Q390 215 480 270" fill="none" stroke="{ORANGE}" stroke-width="3"/>',
            "loop": f'<ellipse cx="390" cy="245" rx="100" ry="62" fill="none" stroke="{BLUE}" stroke-width="6"/><path d="M465 205l23 5-15 18" fill="none" stroke="{ORANGE}" stroke-width="4"/>',
            "edge-loop": f'<path d="M315 200l75-32 75 32v90l-75 32-75-32z" fill="none" stroke="{BLUE}" stroke-width="4"/><path d="M315 200l75 35 75-35m-150 90 75-55 75 55" fill="none" stroke="{ORANGE}" stroke-width="5"/>',
            "edge-ring": f'<path d="M315 200l75-32 75 32v90l-75 32-75-32z" fill="none" stroke="{BLUE}" stroke-width="4"/><path d="M315 200v90m75-55v87m75-122v90" stroke="{ORANGE}" stroke-width="5"/>',
            "boundary-edge": f'<path d="M315 285l75-105 75 105z" fill="#dce2e8" stroke="{BLUE}" stroke-width="4"/><path d="M315 285h150" stroke="{ORANGE}" stroke-width="7"/>',
            "perimeter": f'<path d="M315 195h150v100H315z" fill="#dce2e8" stroke="{ORANGE}" stroke-width="7"/><path d="M340 220h100v50H340z" fill="none" stroke="{BLUE}" stroke-width="3"/>',
            "convex-edge": f'<path d="M310 280l80-85 80 85" fill="#dce2e8" fill-opacity=".7" stroke="{BLUE}" stroke-width="4"/><path d="M310 280l80-85 80 85" fill="none" stroke="{ORANGE}" stroke-width="7"/>',
            "concave-edge": f'<path d="M310 195l80 85 80-85" fill="#dce2e8" fill-opacity=".7" stroke="{BLUE}" stroke-width="4"/><path d="M310 195l80 85 80-85" fill="none" stroke="{ORANGE}" stroke-width="7"/>',
            "tangent-chain": f'<path d="M300 275h70a35 35 0 0 1 70 0h40" fill="none" stroke="{BLUE}" stroke-width="6"/><path d="M370 275a35 35 0 0 1 70 0" fill="none" stroke="{ORANGE}" stroke-width="4"/>',
            "silhouette-edge": f'<path d="M340 290V215a50 50 0 0 1 100 0v75" fill="#dce2e8" stroke="{BLUE}" stroke-width="5"/><path d="M340 290V215a50 50 0 0 1 100 0v75" fill="none" stroke="{ORANGE}" stroke-width="7"/>',
            "normal": f'<path d="M325 280l60-90 65 90z" fill="#dce2e8" stroke="{BLUE}" stroke-width="4"/>{line(385,245,385,165,ORANGE,5)}<circle cx="385" cy="245" r="7" fill="{ORANGE}"/>',
            "axis": f'{line(390,315,390,175,ORANGE,5)}<ellipse cx="390" cy="245" rx="70" ry="35" fill="none" stroke="{BLUE}" stroke-width="4"/><path d="M320 245v-45m140 45v-45" stroke="{BLUE}" stroke-width="4"/>',
            "plane": f'<path d="M310 275l70-65 105 10-70 65z" fill="#dce2e8" fill-opacity=".85" stroke="{BLUE}" stroke-width="4"/><path d="M310 275l105 10" stroke="{ORANGE}" stroke-width="4"/>',
            "midplane": f'<path d="M315 205l60-30v110l-60 30z M405 205l60-30v110l-60 30z" fill="#dce2e8" stroke="{BLUE}" stroke-width="4"/><path d="M390 165v160" stroke="{ORANGE}" stroke-width="4" stroke-dasharray="8 6"/>',
            "centerline": f'<circle cx="390" cy="245" r="65" fill="none" stroke="{BLUE}" stroke-width="5"/>{line(285,245,495,245,ORANGE,3,"12 7")}{line(390,150,390,340,ORANGE,3,"12 7")}',
            "origin": f'{line(320,280,465,280,BLUE,4)}{line(350,310,350,175,BLUE,4)}{line(350,280,430,205,ORANGE,4)}<circle cx="350" cy="280" r="8" fill="{ORANGE}"/>',
            "profile": f'<path d="M300 280Q330 180 365 260T430 220Q455 195 480 280" fill="none" stroke="{BLUE}" stroke-width="7"/><path d="M300 295h180" stroke="{ORANGE}" stroke-width="3"/>',
            "path": f'<path d="M305 285C330 190 365 300 390 220S445 185 475 270" fill="none" stroke="{ORANGE}" stroke-width="6"/><circle cx="305" cy="285" r="6" fill="{BLUE}"/><circle cx="475" cy="270" r="6" fill="{BLUE}"/>',
            "cross-section": f'<path d="M310 190h160v115H310z" fill="#dce2e8" stroke="{BLUE}" stroke-width="4"/><path d="M365 190v115m50-115v115" stroke="{ORANGE}" stroke-width="5"/><path d="M325 205l25 25m-25 5 25 25m-25 5 25 25" stroke="{BLUE}" stroke-width="2"/>',
            "manifold": f'<path d="M310 210h160v80H310z M330 230h120v40H330z" fill="#c9cdd2" fill-rule="evenodd" stroke="{BLUE}" stroke-width="4"/><path d="M330 230h120v40H330z" fill="white" stroke="{ORANGE}" stroke-width="3"/>',
            "non-manifold": f'<path d="M325 285l65-100 65 100z M390 185l0 100m0-45 75 45" fill="#dce2e8" fill-opacity=".7" stroke="{BLUE}" stroke-width="4"/><circle cx="390" cy="240" r="9" fill="{ORANGE}"/>',
            "n-gon": f'<path d="M390 170l63 22 38 58-38 58h-126l-38-58 38-58z" fill="#dce2e8" stroke="{BLUE}" stroke-width="4"/><path d="M390 170v138m-101-58h202m-164-58 126 116m0-116L327 308" stroke="{ORANGE}" stroke-width="2"/>',
            "quad": f'<path d="M315 190h150v115H315z" fill="#dce2e8" stroke="{BLUE}" stroke-width="4"/><path d="M390 190v115m-75-57h150" stroke="{ORANGE}" stroke-width="3"/>',
            "triangle-tri": f'<path d="M390 175l100 140H290z" fill="#dce2e8" stroke="{BLUE}" stroke-width="4"/><path d="M390 175v140m-100 0 100-70 100 70" stroke="{ORANGE}" stroke-width="3"/>',
            "pole": f'<path d="M390 180l-75 45 15 85h120l15-85z" fill="#dce2e8" stroke="{BLUE}" stroke-width="4"/><circle cx="390" cy="180" r="12" fill="{ORANGE}"/><path d="M390 192v118m-75-85 75 35 75-35" stroke="{BLUE}" stroke-width="3"/>',
            "mesh": f'<path d="M315 200l75-35 75 35v90l-75 35-75-35z M315 200l75 48 75-48m-150 90 75-42 75 42m-75-125v170m-75-80h150" fill="none" stroke="{BLUE}" stroke-width="3"/><path d="M315 200l75 48" stroke="{ORANGE}" stroke-width="5"/>',
            "b-rep": f'<path d="M320 205l70-35 70 35v85l-70 35-70-35z M390 170v85m70-50-70 50-70-50m70 50v100" fill="#dce2e8" stroke="{BLUE}" stroke-width="4"/><circle cx="390" cy="255" r="6" fill="{ORANGE}"/>',
            "nurbs": f'<path d="M300 270Q350 165 390 240T480 205" fill="none" stroke="{BLUE}" stroke-width="5"/><path d="M310 285l35-75 45 30 40-65 40 50" fill="none" stroke="{ORANGE}" stroke-width="3" stroke-dasharray="6 5"/><g fill="{ORANGE}"><circle cx="310" cy="285" r="5"/><circle cx="345" cy="210" r="5"/><circle cx="390" cy="240" r="5"/><circle cx="430" cy="175" r="5"/><circle cx="470" cy="225" r="5"/></g>',
            "seam": f'<path d="M340 185a50 25 0 0 1 100 0v120a50 25 0 0 1-100 0z" fill="#dce2e8" stroke="{BLUE}" stroke-width="4"/><path d="M340 185v120" stroke="{ORANGE}" stroke-width="5" stroke-dasharray="7 5"/>',
            "winding-order": f'<path d="M320 285l70-100 70 100z" fill="#dce2e8" stroke="{BLUE}" stroke-width="4"/><path d="M345 270l43-62 44 62" fill="none" stroke="{ORANGE}" stroke-width="4"/><path d="M390 235l30 26-30 9" fill="none" stroke="{ORANGE}" stroke-width="3"/>',
            "bounding-box": f'<path d="M320 215l65-35 85 25v100l-65 30-85-30z M320 215l85 25 65-35m-65 35v120" fill="#c9cdd2" stroke="{BLUE}" stroke-width="4"/><path d="M300 190h175v165H300z" fill="none" stroke="{ORANGE}" stroke-width="3" stroke-dasharray="8 6"/>',
            "centroid": f'<path d="M315 290l45-100 55 30 55-10-35 95z" fill="#dce2e8" stroke="{BLUE}" stroke-width="4"/><path d="M390 155v175m-90-85h180" stroke="{ORANGE}" stroke-width="3" stroke-dasharray="7 6"/><circle cx="390" cy="245" r="10" fill="{ORANGE}" stroke="white" stroke-width="3"/>'
        }
        return topology.get(entry["id"], f'<path d="M315 290l70-110 70 110z" fill="#c9cdd2" stroke="{BLUE}" stroke-width="4"/><circle cx="385" cy="180" r="7" fill="{ORANGE}"/>')
    if "vertex" in name or "point" in name:
        return f'<circle cx="390" cy="242" r="14" fill="{ORANGE}" stroke="{BLUE}" stroke-width="3"/>{line(310,242,470,242,BLUE,4)}{line(390,175,390,310,BLUE,4)}'
    if "edge" in name or "loop" in name or "ring" in name:
        return f'<path d="M320 200l130 0v90H320z M320 200l45-28h130l-45 28m0 0v90l45-28v-90" fill="#c9cdd2" stroke="{BLUE}" stroke-width="4"/><path d="M320 200h130v90H320z" fill="none" stroke="{ORANGE}" stroke-width="6"/>'
    if "normal" in name or "axis" in name or "centroid" in name or "origin" in name:
        return f'<path d="M320 278l52-83 55 83z" fill="#c9cdd2" stroke="{BLUE}" stroke-width="4"/>{line(372,240,455,180,ORANGE,4)}<circle cx="372" cy="240" r="6" fill="{ORANGE}"/>'
    return f'<path d="M315 290l70-110 70 110z M315 290h140 M385 180v110" fill="#c9cdd2" stroke="{BLUE}" stroke-width="4"/><circle cx="315" cy="290" r="7" fill="{ORANGE}"/><circle cx="385" cy="180" r="7" fill="{ORANGE}"/><circle cx="455" cy="290" r="7" fill="{ORANGE}"/>'


def architecture_markup(entry: dict) -> str:
    """Architectural profiles and openings, kept explicitly schematic."""
    name = entry["name"].casefold()
    if "arch" in name or name in {"lancet", "keystone", "voussoir"}:
        spring = 235 if "segmental" in name or "basket" in name or "flat" in name else 195
        if "pointed" in name or "lancet" in name or "ogee" in name or "trefoil" in name or "tudor" in name:
            roof = "M305 260 Q320 195 390 170 Q460 195 475 260"
        elif "horseshoe" in name:
            roof = "M305 260 Q285 155 390 155 Q495 155 475 260"
        elif "ellipse" in name or "parabolic" in name:
            roof = "M305 260 Q390 155 475 260"
        else:
            roof = f"M305 260 A85 {max(25, 260-spring)} 0 0 1 475 260"
        return f'<path d="{roof} L475 320H305Z" fill="#c9cdd2" stroke="{BLUE}" stroke-width="5"/><path d="{roof} M305 260H475" fill="none" stroke="{ORANGE}" stroke-width="5"/>'
    if any(k in name for k in ("molding", "moulding", "cove", "cavetto", "cyma", "ogee", "ovolo", "scotia", "torus", "astragal", "fillet", "quarter-round")):
        if "cyma" in name or "ogee" in name:
            profile = "M300 305H345 Q365 305 375 280 Q385 255 405 250 Q430 244 438 220 Q446 195 480 195V305Z"
        elif "cove" in name or "cavetto" in name or "scotia" in name:
            profile = "M300 305H345 Q345 245 405 225 Q440 215 450 195H480V305Z"
        elif "quarter" in name or "ovolo" in name or "astragal" in name:
            profile = "M300 305H390 A70 70 0 0 1 460 235 V195 H480V305Z"
        else:
            profile = "M300 305H365 A45 45 0 0 1 455 305 V195 H480V305Z"
        return f'<path d="{profile}" fill="#c9cdd2" stroke="{BLUE}" stroke-width="5"/><path d="M300 305H480" stroke="{ORANGE}" stroke-width="5"/>'
    if any(k in name for k in ("column", "baluster", "post", "pilaster")):
        grooves = "".join(f'<path d="M{355+i*14} 185v125" stroke="{ORANGE}" stroke-width="3"/>' for i in range(4)) if "fluted" in name or "baluster" in name else ""
        return f'<path d="M330 175h120v18h-120z M345 193h90v115h-90z M325 308h130v20H325z" fill="#c9cdd2" stroke="{BLUE}" stroke-width="4"/>{grooves}'
    return f'<path d="M300 285h180v40H300z M325 245h130v40H325z M350 205h80v40h-80z M375 165h30v40h-30z" fill="#c9cdd2" stroke="{BLUE}" stroke-width="4"/><path d="M300 285h180" stroke="{ORANGE}" stroke-width="5"/>'


def cut_feature_markup(entry: dict) -> str:
    """Section-style cut diagram for holes, slots, pockets and grooves."""
    name, category = entry["name"].casefold(), entry["category"]
    stock = f'<path d="M285 205h210v105H285z" fill="#c9cdd2" stroke="{BLUE}" stroke-width="4"/>'
    if "slot" in name or category == "slot":
        if "arc" in name or "radial" in name:
            feature = f'<path d="M335 270 A65 65 0 0 1 445 235" fill="none" stroke="white" stroke-width="23"/><path d="M335 270 A65 65 0 0 1 445 235" fill="none" stroke="{ORANGE}" stroke-width="5" stroke-dasharray="8 6"/>'
        elif "keyhole" in name or "finger" in name:
            feature = '<circle cx="355" cy="247" r="24" fill="white"/><path d="M355 244h88v20h-88z" fill="white"/>' + f'<circle cx="355" cy="247" r="24" fill="none" stroke="{ORANGE}" stroke-width="4"/><path d="M355 227h88v40h-88" fill="none" stroke="{ORANGE}" stroke-width="4"/>'
        elif "v-notch" in name or "notch" in name or "kerf" in name:
            feature = '<path d="M365 205v55l25 25 25-25v-55z" fill="white"/>' + f'<path d="M365 205v55l25 25 25-25v-55" fill="none" stroke="{ORANGE}" stroke-width="5"/>'
        else:
            feature = f'<rect x="330" y="238" width="120" height="36" rx="18" fill="white" stroke="{ORANGE}" stroke-width="5"/>'
    elif "counterbore" in name or "stepped" in name or "counterdrill" in name:
        feature = f'<path d="M350 205v35h80v-35 M365 240v70h50v-70" fill="white" stroke="{ORANGE}" stroke-width="5"/><path d="M350 240h80" stroke="{ORANGE}" stroke-width="4"/>'
    elif "countersink" in name or "taper" in name or "angled" in name:
        feature = f'<path d="M335 205l28 25v80h54v-80l28-25" fill="white" stroke="{ORANGE}" stroke-width="5"/>'
    elif "blind" in name or "pocket" in name or category == "recess":
        feature = f'<path d="M350 205v60q40 18 80 0v-60" fill="white" stroke="{ORANGE}" stroke-width="5"/><path d="M360 265h60" stroke="{BLUE}" stroke-width="3" stroke-dasharray="5 5"/>'
    else:
        feature = f'<path d="M365 205v105h50V205" fill="white" stroke="{ORANGE}" stroke-width="5"/>'
    return stock + feature + f'<path d="M390 185v28m-8-9 8 9 8-9" fill="none" stroke="{ORANGE}" stroke-width="3"/>'


def process_markup(entry: dict) -> str:
    """Compact family drawing for motion, fabrication and print concepts."""
    category, name = entry["category"], entry["name"].casefold()
    if category == "spring-flexure":
        if "leaf" in name or "flexure" in name or "cantilever" in name:
            return f'<path d="M310 300h36v-65q0-45 50-45h78" fill="none" stroke="{BLUE}" stroke-width="14" stroke-linejoin="round"/><path d="M350 235q20-20 40 0t40 0" fill="none" stroke="{ORANGE}" stroke-width="4"/>'
        if "wave" in name:
            path = "M300 245q18-70 36 0t36 0t36 0t36 0t36 0"
        elif "clock" in name or "constant-force" in name:
            path = "M390 245 C390 185 455 185 455 245 C455 310 325 310 325 245 C325 205 352 190 370 205"
        else:
            path = "M330 300 C480 300 300 275 450 255 C510 245 300 225 450 205 C500 198 380 185 370 180"
        return f'<path d="{path}" fill="none" stroke="{BLUE}" stroke-width="8" stroke-linecap="round"/><path d="M320 315h140" stroke="{ORANGE}" stroke-width="4"/>'
    if category == "power-transmission":
        if "gear" in name or "sprocket" in name or "ratchet" in name:
            teeth=[]
            for i in range(48):
                a=i*math.tau/48; r=93 if i%4 in (0,1) else 78
                teeth.append(f'{390+math.cos(a)*r:.1f},{245+math.sin(a)*r:.1f}')
            return f'<polygon points="{" ".join(teeth)}" fill="#c9cdd2" stroke="{BLUE}" stroke-width="5"/><circle cx="390" cy="245" r="30" fill="white" stroke="{ORANGE}" stroke-width="5"/>'
        if "key" in name or "keyseat" in name or "spline" in name or "flat" in name:
            return f'<path d="M300 225h180v55H300z" fill="#c9cdd2" stroke="{BLUE}" stroke-width="5"/><path d="M360 220v-18h60v18" fill="{ORANGE}" stroke="{ORANGE}" stroke-width="4"/><ellipse cx="390" cy="225" rx="90" ry="24" fill="none" stroke="{BLUE}" stroke-width="4"/>'
        return f'<circle cx="390" cy="245" r="76" fill="#c9cdd2" stroke="{BLUE}" stroke-width="5"/><circle cx="390" cy="245" r="28" fill="white" stroke="{ORANGE}" stroke-width="5"/><path d="M315 225h-45v40h45m150-40h45v40h-45" fill="none" stroke="{BLUE}" stroke-width="9"/>'
    if category == "sheet-metal":
        if "hem" in name or "edge" in name:
            profile = "M305 280h110v-75q0-38 38-38t38 38"
        elif "bend" in name or "flange" in name or "jog" in name:
            profile = "M305 285h90v-75h90"
        elif "louver" in name or "lance" in name:
            profile = "M305 270h52l20-40 45 28 53-8"
        else:
            profile = "M300 280h180v25H300z M370 280v-70h40v70"
        return f'<path d="{profile}" fill="none" stroke="#7c9cbf" stroke-width="24" stroke-linejoin="round"/><path d="{profile}" fill="none" stroke="{ORANGE}" stroke-width="5" stroke-linejoin="round"/>'
    if category == "print-3d":
        if "infill" in name or "lattice" in name or "support" in name:
            lines=[]
            for i in range(7):
                x=315+i*24
                lines.extend([f'<path d="M{x} 190l105 120 M{x+105} 190L{x} 310" stroke="{ORANGE}" stroke-width="2"/>'])
            return f'<path d="M305 190h170v120H305z" fill="#f5f7f8" stroke="{BLUE}" stroke-width="4"/>' + "".join(lines)
        return f'<path d="M315 300h150v-95h-35v55h-80v-35h-35z" fill="#c9cdd2" stroke="{BLUE}" stroke-width="4"/><path d="M315 300h150M315 284h115M350 260h80M350 244h80M350 228h80M350 212h80" stroke="{ORANGE}" stroke-width="3"/>'
    if category == "molding-casting":
        return f'<path d="M300 195h180v48H300z M300 270h180v48H300z" fill="#c9cdd2" stroke="{BLUE}" stroke-width="4"/><path d="M370 195v75h40v48" fill="none" stroke="{ORANGE}" stroke-width="8"/><path d="M390 165v30m-8-9 8 9 8-9" fill="none" stroke="{ORANGE}" stroke-width="3"/>'
    return ""


def section_markup(entry: dict) -> str:
    name = entry["name"].casefold()
    if any(k in name for k in ("hollow", "tube", "channel", "section", "strut", "rail", "slot")):
        outer = '<path d="M300 180h180v140H300z" fill="#c9cdd2" stroke="{b}" stroke-width="5"/>'.format(b=BLUE)
        if "circular" in name or "round" in name or "oval" in name:
            outer = '<ellipse cx="390" cy="250" rx="100" ry="78" fill="#c9cdd2" stroke="{b}" stroke-width="5"/>'.format(b=BLUE)
            inner = '<ellipse cx="390" cy="250" rx="60" ry="42" fill="white" stroke="{o}" stroke-width="4"/>'.format(o=ORANGE)
            return outer + inner
        inner = '<path d="M325 205h130v90H325z" fill="white" stroke="{o}" stroke-width="4"/>'.format(o=ORANGE)
        if "channel" in name or name.startswith("c-") or name.startswith("u-"):
            inner = '<path d="M340 210v80h95v-18h-75v-44h75v-18z" fill="white" stroke="{o}" stroke-width="4"/>'.format(o=ORANGE)
        elif "t-slot" in name or "v-slot" in name:
            inner = '<path d="M370 205h40v35h40v30h-40v35h-40v-35h-40v-30h40z" fill="white" stroke="{o}" stroke-width="4"/>'.format(o=ORANGE)
        return outer + inner
    profiles = {
        "i": "M315 180h150v32h-58v92h-34v-92h-58z",
        "h": "M315 180h150v32h-58v92h-34v-92h-58z",
        "t": "M300 180h180v32h-74v92h-32v-92h-74z",
        "angle": "M315 180h150v32H350v92h-35z",
        "z": "M315 180h150v32h-58v60h58v32H315v-32h58v-60h-58z",
        "sigma": "M315 180h150v28h-100v30h85v28h-85v38h100v30H315z",
        "v": "M315 180h36v72l39 38 39-38v-72h36v86l-75 72-75-72z",
    }
    key = "i" if "i-section" in name else "h" if name.startswith("h-section") else "t" if name.startswith("t-section") else "z" if name.startswith("z-") else "sigma" if "sigma" in name else "v" if name.startswith("v-") else "angle" if "angle" in name else "i"
    return f'<path d="{profiles[key]}" fill="#c9cdd2" stroke="{BLUE}" stroke-width="5" stroke-linejoin="round"/><path d="M315 180h{465 if key == "t" else 465}" stroke="{ORANGE}" stroke-width="4"/>'


def solid_markup(entry: dict) -> str:
    name = entry["name"].casefold()
    if "sphere" in name or name in {"ball", "ellipsoid", "ovoid solid", "lens"}:
        return f'<ellipse cx="390" cy="245" rx="88" ry="72" fill="#c9cdd2" stroke="{BLUE}" stroke-width="5"/><path d="M305 245q85-72 170 0 M390 173q-35 72 0 144" fill="none" stroke="{ORANGE}" stroke-width="3"/>'
    if "torus" in name or "tube" in name:
        return f'<ellipse cx="390" cy="245" rx="112" ry="72" fill="none" stroke="{BLUE}" stroke-width="34"/><ellipse cx="390" cy="245" rx="112" ry="72" fill="none" stroke="{ORANGE}" stroke-width="4"/>'
    if "cylinder" in name or "barrel" in name or "prism" in name:
        return f'<path d="M315 205a75 28 0 0 1 150 0v85a75 28 0 0 1-150 0z" fill="#c9cdd2" stroke="{BLUE}" stroke-width="5"/><ellipse cx="390" cy="205" rx="75" ry="28" fill="#c9cdd2" stroke="{ORANGE}" stroke-width="4"/><path d="M315 290a75 28 0 0 0 150 0" fill="none" stroke="{BLUE}" stroke-width="4"/>'
    if "cone" in name or "pyramid" in name or "obelisk" in name or "wedge" in name:
        apex = 185 if "cone" in name else 170
        return f'<path d="M390 {apex}l110 130H280z M390 {apex}v130m0-130-70 130" fill="#c9cdd2" stroke="{BLUE}" stroke-width="5"/><path d="M280 315h220" stroke="{ORANGE}" stroke-width="4"/>'
    if "sphere" in name:
        return f'<circle cx="390" cy="245" r="82" fill="#c9cdd2" stroke="{BLUE}" stroke-width="5"/>'
    return f'<path d="M315 205l75-38 75 38v85l-75 38-75-38z M390 167v85m75-47-75 47-75-47m75 47v85" fill="#c9cdd2" stroke="{BLUE}" stroke-width="5"/><path d="M315 205l75 47 75-47" fill="none" stroke="{ORANGE}" stroke-width="4"/>'


def misc_family_markup(entry: dict) -> str:
    """Deterministic family sketches for the remaining product/CAD concepts."""
    category, name = entry["category"], entry["name"].casefold()
    if category in {"edge", "corner"}:
        if any(k in name for k in ("chamfer", "bevel", "miter", "knife", "sharp")):
            profile = "M300 185H390L455 250V310H300Z"
        elif any(k in name for k in ("ogee", "s-curve", "roman")):
            profile = "M300 185H365Q410 185 390 230Q370 270 415 270Q455 270 455 310H300Z"
        elif any(k in name for k in ("cove", "concave", "undercut")):
            profile = "M300 185H360Q360 265 435 270L455 275V310H300Z"
        elif any(k in name for k in ("bead", "bullnose", "round", "radius", "fillet", "pencil")):
            profile = "M300 185H375A40 40 0 0 1 455 225V310H300Z"
        elif "step" in name or "lipped" in name or "drip" in name:
            profile = "M300 185H405V225H435V270H455V310H300Z"
        else:
            profile = "M300 185H395Q435 185 455 225V310H300Z"
        return f'<path d="M300 185h155v125H300z" fill="#c9cdd2" stroke="{BLUE}" stroke-width="4"/><path d="{profile}" fill="white" stroke="{ORANGE}" stroke-width="6" stroke-linejoin="round"/><path d="M300 310h155" stroke="{BLUE}" stroke-width="4"/>'
    if category in {"enclosure", "furniture", "protrusion", "handle"}:
        if category == "handle" or "handle" in name or "pull" in name or "knob" in name:
            if "bar" in name or "pull" in name or "grab" in name:
                form = f'<path d="M330 285v-75q0-60 60-60t60 60v75" fill="none" stroke="{ORANGE}" stroke-width="14" stroke-linecap="round"/><path d="M310 285h40m80 0h40" stroke="{BLUE}" stroke-width="14"/>'
            else:
                form = f'<path d="M390 195v75" stroke="{BLUE}" stroke-width="22"/><ellipse cx="390" cy="190" rx="58" ry="28" fill="#c9cdd2" stroke="{ORANGE}" stroke-width="5"/>'
            return form
        if category == "furniture":
            if any(k in name for k in ("leg", "foot", "base", "pedestal")):
                return f'<path d="M340 185h100v48l-18 92h-64l-18-92z" fill="#c9cdd2" stroke="{BLUE}" stroke-width="5"/><path d="M340 230h100" stroke="{ORANGE}" stroke-width="5"/>'
            return f'<path d="M300 190h180v28H300z M315 218v95h18v-75h114v75h18v-95z" fill="#c9cdd2" stroke="{BLUE}" stroke-width="5"/><path d="M333 243h114" stroke="{ORANGE}" stroke-width="5"/>'
        if category == "enclosure":
            if any(k in name for k in ("window", "lens", "display", "screen")):
                return f'<path d="M300 190h180v125H300z M325 212h130v80H325z" fill="#c9cdd2" fill-rule="evenodd" stroke="{BLUE}" stroke-width="5"/><path d="M325 212h130v80H325z" fill="#ffe3cf" stroke="{ORANGE}" stroke-width="5"/>'
            return f'<path d="M300 205l90-42 90 42v95l-90 38-90-38z" fill="#c9cdd2" stroke="{BLUE}" stroke-width="5"/><path d="M300 205l90 42 90-42M390 247v91" fill="none" stroke="{ORANGE}" stroke-width="5"/>'
        return f'<path d="M325 220h130v80H325z M355 220v-35h70v35" fill="#c9cdd2" stroke="{BLUE}" stroke-width="5"/><path d="M355 220v-35h70v35" fill="none" stroke="{ORANGE}" stroke-width="6"/>'
    if category in {"fit-assembly", "hinge-joint"}:
        if any(k in name for k in ("hinge", "pivot", "revolute", "barrel")):
            return f'<path d="M320 190h50v120h-50z M410 190h50v120h-50z" fill="#c9cdd2" stroke="{BLUE}" stroke-width="4"/><g fill="{ORANGE}" stroke="{BLUE}" stroke-width="3"><ellipse cx="390" cy="205" rx="19" ry="12"/><path d="M371 205v25q19 15 38 0v-25z"/><ellipse cx="390" cy="230" rx="19" ry="12"/><path d="M371 230v25q19 15 38 0v-25z"/></g>'
        if any(k in name for k in ("snap", "clip", "latch", "catch")):
            return f'<path d="M305 260h190v50H305z" fill="#c9cdd2" stroke="{BLUE}" stroke-width="4"/><path d="M340 260v-70h22v48h92l25 20-17 20-17-16h-83" fill="none" stroke="{ORANGE}" stroke-width="10" stroke-linejoin="round"/>'
        return f'<path d="M300 205h85v45h-85z M415 250h85v45h-85z" fill="#c9cdd2" stroke="{BLUE}" stroke-width="4"/><path d="M385 218h30v64h-30z" fill="{ORANGE}" stroke="{BLUE}" stroke-width="3"/><path d="M375 230h-22m82 40h22" stroke="{BLUE}" stroke-width="4"/>'
    if category == "construction":
        before = f'<path d="M300 220h70v70h-70z" fill="#c9cdd2" stroke="{BLUE}" stroke-width="4"/>'
        after = f'<path d="M425 250l55-30v70l-55 30z M425 250l-55-30v70l55 30" fill="#c9cdd2" stroke="{BLUE}" stroke-width="4"/>'
        return before + f'<path d="M380 250h34m-12-10 12 10-12 10" fill="none" stroke="{ORANGE}" stroke-width="5"/>' + after
    if category == "deformation":
        if "mirror" in name or "reflection" in name:
            return f'<path d="M315 280l45-75 45 75z M420 280l45-75 45 75z" fill="#c9cdd2" stroke="{BLUE}" stroke-width="4"/><path d="M405 180v140" stroke="{ORANGE}" stroke-width="4" stroke-dasharray="7 6"/>'
        return f'<path d="M300 220h80v70h-80z" fill="none" stroke="{BLUE}" stroke-width="4"/><path d="M410 235q35-40 80 0v55h-80z" fill="#c9cdd2" stroke="{ORANGE}" stroke-width="5"/><path d="M385 255h18m-8-10 10 10-10 10" fill="none" stroke="{ORANGE}" stroke-width="4"/>'
    if category == "machining":
        return cut_feature_markup({**entry, "category": "recess" if any(k in name for k in ("pocket", "groove", "bore")) else "hole"})
    if category == "weld":
        if "spot" in name or "plug" in name:
            return f'<path d="M300 210h180v35H300z M300 255h180v35H300z" fill="#c9cdd2" stroke="{BLUE}" stroke-width="4"/><circle cx="390" cy="252" r="21" fill="{ORANGE}" stroke="{BLUE}" stroke-width="4"/>'
        return f'<path d="M300 225h75l15 20 15-20h75v45h-75l-15-20-15 20h-75z" fill="#c9cdd2" stroke="{BLUE}" stroke-width="4"/><path d="M375 225l15 20 15-20" fill="{ORANGE}" stroke="{ORANGE}" stroke-width="6"/>'
    if category == "jewelry":
        if "band" in name or "ring" in name or "shank" in name:
            return f'<ellipse cx="390" cy="245" rx="80" ry="55" fill="none" stroke="{BLUE}" stroke-width="19"/><ellipse cx="390" cy="245" rx="80" ry="55" fill="none" stroke="{ORANGE}" stroke-width="4"/><path d="M360 190l30-40 30 40" fill="#c9cdd2" stroke="{ORANGE}" stroke-width="5"/>'
        return f'<path d="M390 175l58 38-22 86h-72l-22-86z" fill="#c9cdd2" stroke="{BLUE}" stroke-width="5"/><path d="M390 175v124m-58-86h116m-94 86 36-124 36 124" fill="none" stroke="{ORANGE}" stroke-width="3"/>'
    if category == "freeform-lattice":
        if "lattice" in name or "voronoi" in name or "gyroid" in name:
            return f'<path d="M300 205l60-35 60 35 60-35v115l-60 35-60-35-60 35z M300 205l60 80 60-80 60 80m-120-80v115m60-80v80" fill="none" stroke="{ORANGE}" stroke-width="4"/><path d="M300 205l60-35 60 35 60-35v115l-60 35-60-35-60 35z" fill="none" stroke="{BLUE}" stroke-width="4"/>'
        return f'<path d="M300 275q45-105 90-25t90-50v95H300z" fill="#c9cdd2" stroke="{BLUE}" stroke-width="5"/><path d="M300 275q45-105 90-25t90-50" fill="none" stroke="{ORANGE}" stroke-width="5"/>'
    return ""


def shape_markup(entry: dict) -> str:
    variant = entry["variant"]
    family = entry["family"]
    if entry.get("contentStatus") == "draft-imported" and variant.startswith("draft-"):
        # Draft status stays visible in the catalogue. This only enables the
        # family sketcher to recognize the imported term's underlying variant.
        variant = variant.removeprefix("draft-")
        entry = {**entry, "variant": variant}
    if entry["category"] == "locking":
        return locking_diagram(entry)
    # Plates use one coordinate system and palette; SVG text is never rasterized.
    if family == "shape2d":
        return shape2d_markup(entry)
    category = entry["category"]
    if category == "texture":
        return texture_markup(entry)
    if category == "pattern":
        return pattern_markup(entry)
    if category == "thread-fastener":
        return fastener_markup(entry)
    if category == "joinery":
        return joinery_markup(entry)
    if category in {"dimension-gdt", "view", "topology", "continuity"}:
        return drafting_markup(entry)
    if category == "architecture":
        return architecture_markup(entry)
    if category in {"hole", "slot", "recess"}:
        return cut_feature_markup(entry)
    if category in {"spring-flexure", "power-transmission", "sheet-metal", "print-3d", "molding-casting"}:
        return process_markup(entry)
    if category == "solid":
        return solid_markup(entry)
    if category == "polyhedron":
        if variant == "stellated-octahedron":
            return f'<path d="M390 160l30 75 100 10-75 48 28 82-83-48-83 48 28-82-75-48 100-10z M390 160v167m-83-34 166 0m-83-92 55 140m-55-140-55 140" fill="#c9cdd2" fill-opacity=".65" stroke="{ORANGE}" stroke-width="4" stroke-linejoin="round"/>'
        return f'<path d="M390 165l80 35 15 75-95 62-95-62 15-75z M390 165v105m80-70-80 70-80-70m175 75-95-5-95 5m175-75-80 70 15 75m-95-145 80 70-15 75" fill="#c9cdd2" fill-opacity=".65" stroke="{BLUE}" stroke-width="4" stroke-linejoin="round"/><path d="M390 165l80 35-80 70z" fill="#ffe3cf" stroke="{ORANGE}" stroke-width="3"/>'
    if category in {"edge", "corner", "enclosure", "furniture", "protrusion", "handle", "fit-assembly", "hinge-joint", "construction", "deformation", "machining", "weld", "jewelry", "freeform-lattice"}:
        return misc_family_markup(entry)
    if family == "section":
        if entry.get("contentStatus") == "draft-imported":
            return section_markup(entry)
        forms = {
            "i-section": "M320 175h140v32h-52v92h-36v-92h-52z",
            "t-section": "M300 175h180v34h-73v91h-34v-91h-73z",
            "channel": "M320 175h150v34h-112v92h112v34H320z",
            "angle": "M320 175h160v34H356v126h-36z",
        }
        return f'<path d="{forms.get(variant, forms["i-section"])}" fill="{PALE}" stroke="{BLUE}" stroke-width="5" stroke-linejoin="round"/>{line(300,350,480,350,ORANGE,4)}'
    if family in {"solid", "surface"}:
        if variant == "torus":
            return f'<ellipse cx="390" cy="244" rx="125" ry="82" fill="none" stroke="{BLUE}" stroke-width="30"/><ellipse cx="390" cy="244" rx="45" ry="28" fill="white" stroke="{ORANGE}" stroke-width="5"/>'
        if variant in {"ellipsoid", "paraboloid", "saddle", "ruled", "helicoid"}:
            d = "M280 264 Q330 170 390 245 T500 220" if variant in {"saddle", "ruled", "helicoid"} else "M290 280 Q390 135 490 280 Q390 320 290 280"
            return f'<path d="{d}" fill="{PALE}" stroke="{BLUE}" stroke-width="5"/><path d="M300 270 Q390 225 480 270 M330 205 Q390 280 450 205" fill="none" stroke="{ORANGE}" stroke-width="3"/>'
        if variant in {"helix", "spring"}:
            path = "M350 300 C450 285 330 260 430 242 C500 225 330 205 430 187 C480 178 390 170 365 174"
            return f'<path d="{path}" fill="none" stroke="{BLUE}" stroke-width="8" stroke-linecap="round"/>{line(388,165,388,315,ORANGE,2,"5 7")}'
        if variant == "spiral":
            points = []
            for i in range(181):
                t = i / 180 * math.pi * 6
                r = 4 + i / 180 * 83
                points.append((390 + math.cos(t) * r, 242 + math.sin(t) * r * .72))
            d = "M" + " L".join(f"{x:.1f} {y:.1f}" for x, y in points)
            return f'<path d="{d}" fill="none" stroke="{BLUE}" stroke-width="5" stroke-linecap="round"/>'
        if variant in {"dodecahedron", "icosahedron", "octahedron", "tetrahedron"}:
            shapes = {
                "tetrahedron": "M390 165 500 300 280 300z M390 165v135",
                "octahedron": "M390 165 500 240 390 315 280 240z M390 165v150 M280 240h220",
                "dodecahedron": "M390 165 475 195 510 260 450 315 330 315 270 260 305 195z M305 195l85 35 85-35 M270 260l120-30 120 30 M330 315l60-85 60 85",
                "icosahedron": "M390 165 485 205 510 275 390 315 270 275 295 205z M390 165l-95 40 95 35 95-35-95 110-120-40m120 40 120-40 M390 240v75",
            }
            return f'<path d="{shapes[variant]}" fill="{PALE}" stroke="{BLUE}" stroke-width="4" stroke-linejoin="round"/>'
        if variant == "frustum":
            return f'<path d="M330 200 450 200 500 300 280 300z M330 200l-18-24h156l-18 24" fill="{PALE}" stroke="{BLUE}" stroke-width="5" stroke-linejoin="round"/><ellipse cx="390" cy="176" rx="78" ry="17" fill="none" stroke="{ORANGE}" stroke-width="4"/>'
        if variant == "prism":
            return f'<path d="M300 285 350 190 405 285z M390 260l50-95 55 95z M350 190l90-25 M405 285l90-25 M300 285l90-25" fill="{PALE}" stroke="{BLUE}" stroke-width="5" stroke-linejoin="round"/>'
        if variant == "gear":
            teeth = []
            for i in range(40):
                a = i * math.pi / 20
                r = 95 if i % 4 in (1, 2) else 78
                teeth.append((390 + math.cos(a) * r, 242 + math.sin(a) * r))
            points = " ".join(f"{x:.1f},{y:.1f}" for x, y in teeth)
            return f'<polygon points="{points}" fill="{PALE}" stroke="{BLUE}" stroke-width="5"/><circle cx="390" cy="242" r="28" fill="white" stroke="{ORANGE}" stroke-width="5"/>'
        if variant == "arch":
            return f'<path d="M295 300v-65a95 75 0 0 1 190 0v65z" fill="{PALE}" stroke="{BLUE}" stroke-width="5"/><path d="M340 300v-65a50 38 0 0 1 100 0v65" fill="white" stroke="{ORANGE}" stroke-width="4"/>'
        return f'<ellipse cx="390" cy="245" rx="105" ry="72" fill="{PALE}" stroke="{BLUE}" stroke-width="5"/><path d="M300 260q90-100 180 0" fill="none" stroke="{ORANGE}" stroke-width="4"/>'
    if family == "curve":
        d, extras = curve_geometry(entry)
        return f'<path d="{d}" fill="none" stroke="{BLUE}" stroke-width="7" stroke-linecap="round"/>{extras}<path d="M300 320h180" stroke="{ORANGE}" stroke-width="2" stroke-dasharray="5 7"/>'
    # Isometric base block plus an orange, outlined feature; each variant has a distinct cue.
    block = f'<path d="M278 225 390 170 502 225 390 280z" fill="{PALE}" stroke="{BLUE}" stroke-width="4"/><path d="M278 225v82l112 55v-82z" fill="#c9cdd2" stroke="{BLUE}" stroke-width="4"/><path d="M390 280v82l112-55v-82z" fill="#7c9cbf" stroke="{BLUE}" stroke-width="4"/>'
    overlays = {
        "bevel": '<path d="M278 225l30-15v20l-30 15z" fill="{o}" stroke="{o}"/>',
        "fillet": '<path d="M278 225q7-9 16-13" fill="none" stroke="{o}" stroke-width="10"/>',
        "roundover": '<path d="M390 170q10 0 20 5" fill="none" stroke="{o}" stroke-width="10"/>',
        "cove": '<path d="M278 225q10-14 20-18" fill="none" stroke="{o}" stroke-width="8"/>',
        "ogee": '<path d="M278 225q10-16 18-11t13-8" fill="none" stroke="{o}" stroke-width="8"/>',
        "chamfer": '<path d="M278 225l28-14v18l-28 14z" fill="{o}" stroke="{o}"/>',
        "bullnose": '<path d="M278 225q10-10 20-15" fill="none" stroke="{o}" stroke-width="11"/>',
        "clipped-corner": '<path d="M278 225l25-12 18 9-25 13z" fill="{o}"/>',
        "boss": '<ellipse cx="390" cy="222" rx="31" ry="13" fill="{o}"/><path d="M359 222v25q31 20 62 0v-25" fill="#eeb08b" stroke="{o}" stroke-width="3"/>',
        "rib": '<path d="M340 247l50-40 9 6-47 44z" fill="{o}" stroke="{o}"/>',
        "gusset": '<path d="M330 253l58-52v54z" fill="{o}" stroke="{o}"/>',
        "pocket": '<path d="M350 225l40-20 40 20-40 20z" fill="{o}" stroke="{o}" stroke-width="4"/>',
        "groove": '<path d="M338 227l52-26 52 26" fill="none" stroke="{o}" stroke-width="9"/>',
        "bezel": '<path d="M337 220l53-25 53 25-53 26z M354 220l36-17 36 17-36 18z" fill-rule="evenodd" fill="{o}" stroke="{o}" stroke-width="2"/>',
        "lip": '<path d="M390 280v-16l25-12v20z" fill="{o}" stroke="{o}"/>',
        "bezel-setting": '<ellipse cx="390" cy="215" rx="35" ry="18" fill="none" stroke="{o}" stroke-width="8"/><path d="M375 215l15-25 15 25-15 8z" fill="#dceaf2" stroke="{BLUE}" stroke-width="2"/>',
        "corbel": '<path d="M390 245l42 20-42 40z" fill="{o}" stroke="{o}"/>',
        "flange": '<path d="M390 280v-48l20-12v51z" fill="{o}" stroke="{o}"/>',
        "draft-angle": '<path d="M355 220l10 35h48l12-35z" fill="{o}" opacity=".7" stroke="{o}" stroke-width="3"/>',
        "elephant-foot": '<path d="M355 335l35 17 35-17" fill="none" stroke="{o}" stroke-width="8"/>',
        "face-offset": '<path d="M390 170l28-14 40 20-28 14z" fill="{o}" stroke="{o}"/><path d="M430 190v-24" stroke="{o}" stroke-width="4" marker-end="url(#arrow)"/>',
        "thicken": '<path d="M340 222l50-25 50 25-50 25z M350 222l40-20 40 20-40 20z" fill="{o}" fill-rule="evenodd" stroke="{o}"/>',
        "taper": '<path d="M350 230l12 70 55 0 12-70z" fill="{o}" opacity=".72" stroke="{o}" stroke-width="3"/>',
        "twist": '<path d="M360 225l60-30v60l-60 28z" fill="none" stroke="{o}" stroke-width="7"/>',
        "counterbore": '<ellipse cx="390" cy="222" rx="23" ry="12" fill="{o}"/><ellipse cx="390" cy="222" rx="12" ry="7" fill="white"/>',
        "countersink": '<path d="M365 214l25 17 25-17-25-13z" fill="{o}"/><ellipse cx="390" cy="214" rx="25" ry="13" fill="none" stroke="{o}" stroke-width="3"/>',
        "spotface": '<ellipse cx="390" cy="221" rx="29" ry="15" fill="none" stroke="{o}" stroke-width="7"/>',
        "through": '<ellipse cx="390" cy="225" rx="20" ry="11" fill="{o}"/><path d="M390 235v38" stroke="{o}" stroke-width="8" stroke-dasharray="5 5"/>',
        "blind": '<ellipse cx="390" cy="225" rx="20" ry="11" fill="{o}"/><path d="M370 225v28q20 13 40 0v-28" fill="none" stroke="{o}" stroke-width="4"/>',
        "keyway": '<path d="M352 216h74v13h-74z" fill="{o}" stroke="{o}"/>',
        "t-slot": '<path d="M377 205h26v22h21v12h-68v-12h21z" fill="{o}" stroke="{o}"/>',
        "linear": '<g fill="{o}" stroke="{o}"><circle cx="330" cy="235" r="8"/><circle cx="360" cy="235" r="8"/><circle cx="390" cy="235" r="8"/><circle cx="420" cy="235" r="8"/><circle cx="450" cy="235" r="8"/></g>',
        "circular": '<g fill="{o}"><circle cx="390" cy="205" r="7"/><circle cx="418" cy="225" r="7"/><circle cx="407" cy="258" r="7"/><circle cx="373" cy="258" r="7"/><circle cx="362" cy="225" r="7"/></g><circle cx="390" cy="235" r="32" fill="none" stroke="{o}" stroke-dasharray="4 5"/>',
        "miter": '<path d="M330 202l60 34-10 17-60-34z M390 236l53-52 16 15-53 52z" fill="{o}" stroke="{o}"/>',
        "rack-pinion": '<path d="M320 265h130v18H320z" fill="{o}"/><path d="M330 265v-12h12v12m13 0v-12h12v12m13 0v-12h12v12m13 0v-12h12v12" fill="{o}"/><circle cx="440" cy="220" r="28" fill="none" stroke="{o}" stroke-width="8"/>',
        "snap-fit": '<path d="M345 205v75h15v-58h48l15 14 12-12-20-19z" fill="{o}" stroke="{o}"/>',
        "dovetail": '<path d="M345 205h90l-14 22h-62z M345 245h90l-14-22h-62z" fill="{o}" stroke="{o}"/>',
        "weld": '<path d="M335 232h90v13h-90z M380 245l30 30-14 12-30-30z" fill="{o}" stroke="{o}"/>',
    }
    overlay = overlays.get(variant, '<circle cx="390" cy="225" r="24" fill="{o}"/>').replace("{o}", ORANGE)
    extra = ""
    if variant == "blind":
        extra = f'<path d="M420 225v30" stroke="{ORANGE}" stroke-width="3" marker-end="url(#arrow)"/>'
    return block + overlay + extra


def plate_svg(entry: dict) -> str:
    title = esc(entry["name"].upper())
    code = esc(entry["code"])
    definition = esc(entry["definition"])
    dims = entry["sampleDims"]
    display_units = {"mm": "mm", "deg": "°", "count": "count", "none": ""}
    dimension_text = "   ·   ".join(
        f'{d["label"]} {d["value"]} {display_units[d["unit"]]}'.strip() for d in dims
    )
    category_label = esc(next(label for category_id, (_prefix, label) in CATEGORIES.items() if category_id == entry["category"]).upper())
    draft_label = "DRAFT · CONTENT REVIEW PENDING" if entry.get("cadModel") and entry.get("geometryRender") else "DRAFT SCHEMATIC · NOT MEASURED CAD"
    draft_note = f'<text x="1552" y="982" text-anchor="end" class="small draft-note">{draft_label}</text>' if entry.get("contentStatus") == "draft-imported" else ''
    rendered_path = GEOMETRY_SOURCE / entry["id"] / "render" / "beauty.png"
    if entry.get("cadModel") and entry.get("geometryRender") and rendered_path.is_file():
        with Image.open(rendered_path) as render_image:
            webp = BytesIO()
            render_image.convert("RGB").save(webp, format="WEBP", quality=90, method=6)
            image_data = base64.b64encode(webp.getvalue()).decode("ascii")
        shape = f'<image x="96" y="180" width="1408" height="770" href="data:image/webp;base64,{image_data}" preserveAspectRatio="xMidYMid meet"/>'
        anchor_file = GEOMETRY_SOURCE / entry["id"] / "render" / "anchors.json"
        if anchor_file.is_file():
            anchors = json.loads(anchor_file.read_text(encoding="utf-8"))
            left, top, width, height = cad_image_layout(anchors)
            shape = f'<image x="{left}" y="{top}" width="{width}" height="{height}" href="data:image/webp;base64,{image_data}"/>'
            shape += cad_dimensions_markup(entry, anchors) + measured_section_markup(anchors)
    else:
        shape = f'<g transform="translate(800 590) scale(3) translate(-390 -245)">{shape_markup(entry)}</g>'
    # Keep text in vector form and wrap it into bounded footer rows.
    sample_lines, sample_font_size = sample_layout(entry)
    definition_lines = wrap_text(entry["definition"], 108)
    sample_prefix = "MECHANISM REFERENCE: " if entry["category"] == "locking" else "SAMPLE DIMENSIONS: "
    sample_svg = "".join(f'<tspan x="48" dy="{0 if i == 0 else 24}">{sample_prefix if i == 0 else ""}{esc(line_text)}</tspan>' for i, line_text in enumerate(sample_lines[:2]))
    definition_svg = "".join(f'<tspan x="48" dy="{0 if i == 0 else 26}">{esc(line_text)}</tspan>' for i, line_text in enumerate(definition_lines[:2]))
    definition_y = 1082 if len(definition_lines)>1 else 1092
    sample_y = 1138 if len(sample_lines)>1 else 1150
    if entry.get("cadModel") and entry.get("geometryRender") and entry["cadModel"].get("geometryKind") == "open-surface":
        note_text = "Measured CAD surface · area and bounds pass"
    elif entry.get("cadModel") and entry.get("geometryRender"):
        note_text = "Measured BREP + STL render · mesh checks pass"
    elif entry.get("cadModel"):
        note_text = "Measured BREP + STL mesh · render and placement QA pending"
    else:
        note_text = "Illustrative samples · mm unless marked otherwise"
    if entry["category"] == "locking":
        note_text = "Conceptual mechanism reference · manufacturing dimensions not specified"
    footer_note = "Schematic · not to scale" if entry["category"] == "locking" else "Sample dimensions in mm — illustrative"
    return embed_plate_fonts(f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1600 1200" role="img" aria-labelledby="title desc">
<title id="title">{title} — ShapeLex catalogue plate</title><desc id="desc">{definition} Sample dimensions: {dimension_text}.</desc>
<defs><marker id="arrow" markerUnits="userSpaceOnUse" markerWidth="14" markerHeight="8" refX="14" refY="4" orient="auto"><path d="M0 .25L14 4 0 7.75Z" fill="{ORANGE}"/></marker><marker id="dim-arrow" markerUnits="userSpaceOnUse" markerWidth="14" markerHeight="8" refX="14" refY="4" orient="auto-start-reverse"><path d="M0 .25L14 4 0 7.75Z" fill="#1f2937"/></marker></defs>
<style>text{{font-family:Inter,'Noto Sans Symbols','Noto Sans Symbols 2','Noto Sans Math','JetBrains Mono',Arial,sans-serif;fill:{NAVY}}}.eyebrow{{font-size:20px;font-weight:600;letter-spacing:1.5px;fill:{MUTED}}}.catalogue-code{{font-family:'JetBrains Mono',monospace}}.title{{font-size:56px;font-weight:700;letter-spacing:.5px}}.dim{{font-family:'JetBrains Mono','Noto Sans Symbols','Noto Sans Symbols 2','Noto Sans Math',monospace;font-size:22px;font-weight:700;fill:#111827}}.dim-callout{{font-family:'JetBrains Mono','Noto Sans Symbols','Noto Sans Symbols 2','Noto Sans Math',monospace;font-size:22px;font-weight:700;fill:#111827;paint-order:stroke;stroke:#fff;stroke-width:8px;stroke-linejoin:round}}.feature-label{{font-size:24px;font-weight:700;fill:#111827;paint-order:stroke;stroke:#fff;stroke-width:8px;stroke-linejoin:round}}.definition{{font-size:24px;fill:#374151}}.sample{{font-size:{sample_font_size}px;fill:#4b5563}}.small{{font-size:16px;font-style:italic;fill:#9ca3af}}.draft-note{{font-style:normal;font-weight:700;fill:#b45309}}</style>
<rect width="1600" height="1200" fill="#fff"/><rect x="1" y="1" width="1598" height="1198" rx="28" fill="none" stroke="#e3e9ed" stroke-width="2"/>
<text x="48" y="47" class="eyebrow">{category_label}</text><text x="1552" y="47" class="eyebrow catalogue-code" text-anchor="end">{code}</text><path d="M48 72H1552" stroke="#e5e7eb" stroke-width="1"/>
<rect x="48" y="88" width="1504" height="900" rx="16" fill="#fdfefe"/>
{shape}
{draft_note}
<path d="M48 1000H1552" stroke="#e5e7eb" stroke-width="1"/>
<text x="48" y="1048" class="title">{title}</text>
<text x="48" y="{definition_y}" class="definition">{definition_svg}</text><text x="48" y="{sample_y}" class="sample">{sample_svg}</text>
<text x="48" y="1183" class="small">{note_text}</text><text x="1552" y="1183" text-anchor="end" class="small">{footer_note}</text>
</svg>''')


def matching_envelope_dimensions(entry: dict, anchors: dict) -> list[tuple[str, str, str]]:
    """Return only sample dimensions proven equal to an independently measured BREP extent."""
    bounds = anchors.get("projectedBoundingDimensions", {})
    used_axes: set[str] = set()
    result = []
    for dim in entry.get("sampleDims", []):
        if dim.get("unit") != "mm":
            continue
        try:
            value = float(dim["value"])
        except (TypeError, ValueError):
            continue
        label = str(dim["label"]).casefold()
        if "depth" in label:
            axis_order = ("y", "z", "x")
        elif "height" in label or "thickness" in label:
            axis_order = ("z", "y", "x")
        elif "rise" in label:
            axis_order = ("y", "z", "x")
        elif "length" in label:
            axis_order = tuple(sorted(bounds, key=lambda axis: float(bounds[axis]["spanMm"]), reverse=True))
        elif any(word in label for word in ("width", "diameter", "base", "span", "leg size", "flange width")):
            # Widths and diameters are in the profile plane, not the depth axis.
            axis_order = ("x", "y")
        else:
            axis_order = ("x", "y", "z")
        candidates = [(abs(float(bounds[axis]["spanMm"]) - value), axis) for axis in axis_order if axis in bounds and axis not in used_axes]
        if not candidates:
            continue
        delta, axis = min(candidates)
        if delta <= 0.01:
            used_axes.add(axis)
            result.append((axis, str(dim["value"]), dim["label"]))
    return result


def overlay_text_collision_report(entries: list[dict]) -> dict:
    """Check annotation text against itself and the measured CAD silhouette."""
    checked = 0
    collisions = []
    geometry_collisions = []
    image_width, image_height = 770 * 4 / 3, 770
    image_left, image_top = 96 + (1408 - image_width) / 2, 180
    for entry in entries:
        if not entry.get("cadModel"):
            continue
        anchor_file = GEOMETRY_SOURCE / entry["id"] / "render" / "anchors.json"
        if not anchor_file.is_file():
            continue
        anchors = json.loads(anchor_file.read_text(encoding="utf-8"))
        image_left, image_top, image_width, image_height = cad_image_layout(anchors)
        try:
            markup = cad_dimensions_markup(entry, anchors)
        except ValueError as error:
            geometry_collisions.append({"id":entry["id"],"reason":str(error)})
            continue
        if not markup:
            continue
        mask_path = GEOMETRY_SOURCE / entry["id"] / "render" / "mask.png"
        if not mask_path.is_file():
            geometry_collisions.append({"id": entry["id"], "reason": "silhouette mask is missing"})
            continue
        with Image.open(mask_path) as source_mask:
            mask = source_mask.convert("RGBA")
        if mask.size != (800, 600):
            geometry_collisions.append({"id": entry["id"], "reason": f"unexpected silhouette mask size {mask.size}"})
            continue
        root = ET.fromstring(f'<svg xmlns="http://www.w3.org/2000/svg">{markup}</svg>')
        boxes = []
        for element in root.iter("{http://www.w3.org/2000/svg}text"):
            class_name = element.attrib.get("class")
            if class_name not in {"dim-callout", "feature-label"}:
                continue
            x, y = float(element.attrib["x"]), float(element.attrib["y"])
            label = "".join(element.itertext())
            size = 22 if class_name == "dim-callout" else 24
            width = annotation_width(label, class_name)
            left = x - width / 2 if element.attrib.get("text-anchor") == "middle" else x
            box = (left - 4, y - size - 4, left + width + 4, y + size * 0.25 + 4, label)
            boxes.append(box)
            if anchors.get("sectionView") and boxes_overlap(box, INSET_BOX):
                geometry_collisions.append({"id":entry["id"], "label":label, "reason":"text overlaps section inset"})
            px0 = max(0, math.floor((box[0] - image_left) / image_width * mask.width))
            py0 = max(0, math.floor((box[1] - image_top) / image_height * mask.height))
            px1 = min(mask.width, math.ceil((box[2] - image_left) / image_width * mask.width))
            py1 = min(mask.height, math.ceil((box[3] - image_top) / image_height * mask.height))
            if px0 < px1 and py0 < py1:
                alpha = mask.getchannel("A").crop((px0, py0, px1, py1))
                if alpha.getbbox():
                    geometry_collisions.append({"id": entry["id"], "label": label, "maskBoxPx": [px0, py0, px1, py1]})
        for element in root.iter("{http://www.w3.org/2000/svg}path"):
            path_class = element.attrib.get("class")
            if path_class != "dimension-line":
                continue
            points = [float(value) for value in re.findall(r"-?\d+(?:\.\d+)?", element.attrib.get("d", ""))]
            if len(points) != 4:
                geometry_collisions.append({"id": entry["id"], "reason": "malformed dimension line"})
                continue
            x1, y1, x2, y2 = points
            for step in range(10, 91):
                t = step / 100
                px = ((x1 + (x2 - x1) * t) - image_left) / image_width * mask.width
                py = ((y1 + (y2 - y1) * t) - image_top) / image_height * mask.height
                ix, iy = int(px), int(py)
                if 0 <= ix < mask.width and 0 <= iy < mask.height and mask.getpixel((ix, iy))[3] > 0:
                    geometry_collisions.append({"id": entry["id"], "reason": "dimension line crosses the CAD silhouette"})
                    break
        checked += 1
        for index, first in enumerate(boxes):
            for second in boxes[index + 1:]:
                if first[0] < second[2] and second[0] < first[2] and first[1] < second[3] and second[1] < first[3]:
                    collisions.append({"id": entry["id"], "first": first[4], "second": second[4]})
    return {
        "passed": not collisions and not geometry_collisions,
        "entriesChecked": checked,
        "overlaps": collisions,
        "geometryOverlaps": geometry_collisions,
        "scope": "dimension and feature-label text boxes against each other and nontransparent pixels in the exact-camera CAD silhouette mask; dimension lines are sampled against silhouette pixels away from their endpoints; dimension witness extensions and feature leaders are not collision-tested",
    }


def cad_dimensions_markup(entry: dict, anchors: dict) -> str:
    """Project exact model anchors into the fixed plate viewport and annotate supported examples."""
    named = dict(anchors.get("namedProjectedAnchors", {}))
    for axis, record in anchors.get("projectedBoundingDimensions", {}).items():
        named[f"bbox_{axis}_min"] = record["start"]
        named[f"bbox_{axis}_max"] = record["end"]
    image_left, image_top, image_width, image_height = cad_image_layout(anchors)
    mask_path = GEOMETRY_SOURCE / entry["id"] / "render" / "mask.png"
    with Image.open(mask_path) as image:
        silhouette = image.convert("RGBA").getchannel("A")
    occupied: list[tuple[float, float, float, float]] = [INSET_BOX] if anchors.get("sectionView") else []

    def text_box(label: str, x: float, baseline: float, class_name: str) -> tuple[float, float, float, float]:
        # Match the coordinates actually serialized into the SVG. A fraction
        # of a pixel can cross a silhouette boundary after decimal rounding.
        x, baseline = round(x, 1), round(baseline, 1)
        size = 22 if class_name == "dim-callout" else 24
        width = annotation_width(label, class_name)
        left = x - width / 2 if class_name == "dim-callout" else x
        return left - 4, baseline - size - 4, left + width + 4, baseline + size * 0.25 + 4

    def clear_text(label: str, x: float, baseline: float, class_name: str) -> bool:
        box = text_box(label, x, baseline, class_name)
        if box[0] < 48 or box[2] > 1552 or box[1] < 180 or box[3] > 988:
            return False
        if any(box[0] < b[2] and b[0] < box[2] and box[1] < b[3] and b[1] < box[3] for b in occupied):
            return False
        px0 = max(0, math.floor((box[0] - image_left) / image_width * silhouette.width))
        py0 = max(0, math.floor((box[1] - 180) / image_height * silhouette.height))
        px1 = min(silhouette.width, math.ceil((box[2] - image_left) / image_width * silhouette.width))
        py1 = min(silhouette.height, math.ceil((box[3] - 180) / image_height * silhouette.height))
        if px0 < px1 and py0 < py1 and silhouette.crop((px0, py0, px1, py1)).getbbox():
            return False
        return True

    def clear_dimension_line(a: tuple[float, float], b: tuple[float, float]) -> bool:
        a, b = tuple(round(v, 1) for v in a), tuple(round(v, 1) for v in b)
        if not all(48 <= x <= 1552 and 180 <= y <= 988 for x, y in (a, b)):
            return False
        for step in range(10, 91):
            t = step / 100
            px = a[0] + (b[0] - a[0]) * t
            py = a[1] + (b[1] - a[1]) * t
            if anchors.get("sectionView") and INSET_BOX[0] <= px <= INSET_BOX[2] and INSET_BOX[1] <= py <= INSET_BOX[3]:
                return False
            if not (image_left <= px <= image_left + image_width and 180 <= py <= 950):
                continue
            ix = int((px - image_left) / image_width * silhouette.width)
            iy = int((py - 180) / image_height * silhouette.height)
            if 0 <= ix < silhouette.width and 0 <= iy < silhouette.height and silhouette.getpixel((ix, iy)) > 0:
                return False
        return True

    def point(name: str) -> tuple[float, float]:
        a = named[name]
        return image_left + a["x"] * image_width, 180 + a["y"] * image_height

    def dimension(start: str, end: str, label: str, offset: float = 42) -> str:
        x1, y1 = point(start); x2, y2 = point(end)
        dx, dy = x2 - x1, y2 - y1
        length = math.hypot(dx, dy) or 1
        nx, ny = dy / length, -dx / length
        ox, oy = nx * offset, ny * offset
        a, b = (x1 + ox, y1 + oy), (x2 + ox, y2 + oy)
        mx, my = (a[0] + b[0]) / 2, (a[1] + b[1]) / 2
        candidates = [offset, -offset] + [sign * distance for distance in (64, 82, 104, 130, 160, 195, 240, 290, 350, 420, 500, 600, 700, 800, 900) for sign in (1, -1)]
        # Narrow valid gaps between silhouette and viewport borders need a
        # finer search than the coarse preferred positions.
        candidates.extend(sign * distance for distance in range(32, 901, 4) for sign in (1, -1))
        placed = False
        for candidate in candidates:
            label_x = (x1 + nx * candidate + x2 + nx * candidate) / 2
            label_y = (y1 + ny * candidate + y2 + ny * candidate) / 2 - 8
            line_a = (x1 + nx * candidate, y1 + ny * candidate)
            line_b = (x2 + nx * candidate, y2 + ny * candidate)
            if clear_text(label, label_x, label_y, "dim-callout") and clear_dimension_line(line_a, line_b):
                mx, my = label_x, label_y + 8
                a, b = line_a, line_b
                placed = True
                break
        if not placed:
            raise ValueError(f"{entry['id']}: cannot place dimension {label!r} clear of geometry and other labels")
        displacement = math.hypot(a[0] - x1, a[1] - y1)
        ex, ey = (a[0] - x1) / displacement, (a[1] - y1) / displacement
        witness_start_a, witness_start_b = (x1 + ex * 6, y1 + ey * 6), (x2 + ex * 6, y2 + ey * 6)
        witness_end_a, witness_end_b = (a[0] + ex * 8, a[1] + ey * 8), (b[0] + ex * 8, b[1] + ey * 8)
        occupied.append(text_box(label, mx, my - 8, "dim-callout"))
        return (f'<path class="dimension-witness" d="M{witness_start_a[0]:.1f} {witness_start_a[1]:.1f}L{witness_end_a[0]:.1f} {witness_end_a[1]:.1f} M{witness_start_b[0]:.1f} {witness_start_b[1]:.1f}L{witness_end_b[0]:.1f} {witness_end_b[1]:.1f}" fill="none" stroke="#1f2937" stroke-width="1.5"/>'
                f'<path class="dimension-line" d="M{a[0]:.1f} {a[1]:.1f}L{b[0]:.1f} {b[1]:.1f}" fill="none" stroke="#1f2937" stroke-width="1.5" marker-start="url(#dim-arrow)" marker-end="url(#dim-arrow)"/>'
                f'<text x="{mx:.1f}" y="{my-8:.1f}" text-anchor="middle" class="dim-callout">{esc(label)}</text>')

    def feature_label(anchor: str, label: str, dx: float = 170, dy: float = -80) -> str:
        x, y = point(anchor)
        options = [(sx * fx, dy + oy) for fx in (1, 1.5, 2, 2.5) for sx in (-1, 1) for oy in (0, -72, 72)]
        options.extend((0, oy) for oy in (-145, 145, -230, 230, -320, 320))
        options.extend((target_x - x, target_y - y) for target_y in (220, 300, 380, 460, 540, 620, 700, 780, 860, 930)
                       for target_x in (80, 260, 1380, 1520))
        tx, ty = x + dx, y + dy
        placed = False
        for offset_x, offset_y in options:
            test_x, test_y = x + offset_x, y + offset_y
            if clear_text(label.upper(), test_x, test_y, "feature-label"):
                tx, ty = test_x, test_y
                placed = True
                break
        if not placed:
            raise ValueError(f"{entry['id']}: cannot place feature label clear of geometry and other labels")
        occupied.append(text_box(label.upper(), tx, ty, "feature-label"))
        return (f'<path d="M{x:.1f} {y:.1f}L{tx-12:.1f} {ty+5:.1f}" fill="none" stroke="{ORANGE}" stroke-width="3"/><circle cx="{x:.1f}" cy="{y:.1f}" r="6" fill="{ORANGE}" stroke="#c2410c" stroke-width="2"/>'
                f'<text x="{tx:.1f}" y="{ty:.1f}" class="feature-label">{esc(label.upper())}</text><path d="M{tx:.1f} {ty+8:.1f}h140" stroke="{ORANGE}" stroke-width="4"/>')

    def anchor_span(start: str, end: str, prefix: str = "") -> str:
        first, last = named[start]["worldMm"], named[end]["worldMm"]
        value = math.dist(first, last)
        if not math.isfinite(value) or value <= 0:
            raise ValueError(f"{entry['id']}: dimension anchors have a nonpositive or invalid span")
        return f"{prefix}{value:.6g}"

    if entry["id"] == "bezel" and {"open_l", "open_r", "open_f", "open_b", "rim_out_l", "rim_label", "rim_top", "rim_base"}.issubset(named):
        return (dimension("open_l", "open_r", anchor_span("open_l", "open_r"), 50)
                + dimension("open_f", "open_b", anchor_span("open_f", "open_b"), -48)
                + dimension("rim_out_l", "open_l", anchor_span("rim_out_l", "open_l"), 38)
                + dimension("rim_base", "rim_top", anchor_span("rim_base", "rim_top"), 54)
                + feature_label("rim_label", "Bezel"))
    if entry["id"] == "counterbore" and {"through_l", "through_r", "bore_l", "bore_r", "feature_floor"}.issubset(named):
        # The bore floor and rim share the same vertical axis; compute depth
        # from their actual model coordinates rather than an example constant.
        depth = abs(named["bore_l"]["worldMm"][2] - named["feature_floor"]["worldMm"][2])
        return (dimension("through_l", "through_r", anchor_span("through_l", "through_r", "⌀") + " THRU", 42)
                + dimension("bore_l", "bore_r", "⌴ " + anchor_span("bore_l", "bore_r", "⌀") + f" ↧{depth:.6g}", -44)
                + dimension("bbox_x_min", "bbox_x_max", anchor_span("bbox_x_min", "bbox_x_max"), 44)
                + dimension("bbox_y_min", "bbox_y_max", anchor_span("bbox_y_min", "bbox_y_max"), -54)
                + dimension("bbox_z_min", "bbox_z_max", anchor_span("bbox_z_min", "bbox_z_max"), 64)
                + feature_label("feature_focus" if "feature_focus" in named else "feature_floor", "COUNTERBORE", 500, -300))
    if entry["id"] == "fillet" and {"arc_point", "arc_center", "length_l", "length_r", "width_f", "width_b", "height_b", "height_t"}.issubset(named):
        return (dimension("length_l", "length_r", anchor_span("length_l", "length_r"), 48)
                + dimension("width_f", "width_b", anchor_span("width_f", "width_b"), -48)
                + dimension("height_b", "height_t", anchor_span("height_b", "height_t"), 64)
                + dimension("arc_center", "arc_point", anchor_span("arc_center", "arc_point", "R"), 42)
                + feature_label("arc_point", "FILLET"))
    if entry["id"] == "stadium" and {"length_l", "length_r", "width_f", "width_b", "radius_point", "radius_center"}.issubset(named):
        return (dimension("length_l", "length_r", anchor_span("length_l", "length_r"), 48)
                + dimension("width_f", "width_b", anchor_span("width_f", "width_b"), -48)
                + dimension("radius_center", "radius_point", anchor_span("radius_center", "radius_point", "R"), 42))
    measured = {axis: value for axis, value, _label in matching_envelope_dimensions(entry, anchors)}
    result = []
    for offset, axis in zip((44, -52, 62), "xyz"):
        if f"bbox_{axis}_min" not in named or f"bbox_{axis}_max" not in named:
            continue
        # A planar open surface has no thickness to dimension. Coincident
        # endpoints cannot define a dimension line or a displacement normal.
        span = float(anchors["projectedBoundingDimensions"][axis]["spanMm"])
        if span <= 1e-6:
            continue
        # Prefer an authored sample value only when it matches the independently
        # measured model extent. Otherwise label the BREP extent explicitly.
        value = measured.get(axis)
        if value is None:
            span = float(anchors["projectedBoundingDimensions"][axis]["spanMm"])
            value = f"{axis.upper()} {span:.2f}"
        result.append(dimension(f"bbox_{axis}_min", f"bbox_{axis}_max", value, offset))
    if 'feature_focus' in named and entry['category'] not in {'section', 'shape-2d', 'curve', 'surface', 'construction'}:
        result.append(feature_label('feature_focus', entry['name']))
    return "".join(result)


def illustration_status(entry: dict) -> str:
    if entry.get("cadModel") and entry.get("geometryRender"):
        return "measured-cad-render"
    category = entry["category"]
    if category == "locking":
        return "mechanism-schematic"
    if category in {"shape-2d", "curve", "section", "solid", "surface", "polyhedron", "texture", "pattern", "thread-fastener", "joinery", "dimension-gdt", "view", "topology", "continuity", "architecture", "hole", "slot", "recess", "spring-flexure", "power-transmission", "sheet-metal", "print-3d", "molding-casting", "edge", "corner", "enclosure", "furniture", "protrusion", "handle", "fit-assembly", "hinge-joint", "construction", "deformation", "machining", "weld", "jewelry", "freeform-lattice"}:
        return "procedural-schematic"
    variant = entry["variant"].removeprefix("draft-")
    if variant in FEATURE_SKETCH_VARIANTS:
        return "feature-schematic"
    return "generic-schematic"


def service_worker_payload(catalogue_json: bytes) -> bytes:
    """Bind offline resources to the exact catalogue and frontend revision."""
    template = (ROOT / "service-worker.js").read_text()
    digest = hashlib.sha256(catalogue_json)
    for asset in ("index.html", "styles.css", "app.js", "search.js", "service-worker.js"):
        digest.update((ROOT / asset).read_bytes())
    payload, replacements = re.subn(r"const CACHE = '[^']+'", f"const CACHE = 'shapelex-static-{digest.hexdigest()[:20]}'", template, count=1)
    if replacements != 1:
        raise ValueError("Service worker template must declare one cache version")
    return payload.encode()


def main() -> None:
    entries = yaml.safe_load(SOURCE.read_text(encoding="utf-8"))
    taxonomy = yaml.safe_load(TAXONOMY_SOURCE.read_text(encoding="utf-8"))
    taxonomy_by_id = {category["id"]: category for category in taxonomy}
    if set(taxonomy_by_id) != set(CATEGORIES):
        raise ValueError("categories.yaml must define the complete configured taxonomy")
    for category_id, (code, _label) in CATEGORIES.items():
        if taxonomy_by_id[category_id]["code"] != code:
            raise ValueError(f"categories.yaml: unexpected catalogue code for {category_id}")
    if not isinstance(entries, list):
        raise ValueError("entries.yaml must contain a YAML list")
    confusion_groups = yaml.safe_load(CONFUSIONS_SOURCE.read_text(encoding="utf-8"))
    search_mappings = yaml.safe_load(SEARCH_MAPPINGS_SOURCE.read_text(encoding="utf-8"))
    entry_ids = {entry["id"] for entry in entries}
    for mapping in search_mappings:
        if not mapping.get("query") or not mapping.get("ids"):
            raise ValueError("search-mappings.yaml entries require query and ids")
        for target_id in mapping["ids"]:
            if target_id not in entry_ids:
                raise ValueError(f"search-mappings.yaml: unknown id {target_id}")
            entry = next(item for item in entries if item["id"] == target_id)
            tags = entry.setdefault("tags", [])
            if mapping["query"] not in tags:
                tags.append(mapping["query"])
        primary = next(item for item in entries if item["id"] == mapping["ids"][0])
        priorities = primary.setdefault("priorityTags", [])
        if mapping["query"] not in priorities:
            priorities.append(mapping["query"])
    for group in confusion_groups:
        records = group["entries"]
        for record in records:
            if record["id"] not in entry_ids:
                raise ValueError(f"confusion-groups.yaml: unknown id {record['id']}")
        for record in records:
            record_id = record["id"]
            entry = next(item for item in entries if item["id"] == record_id)
            confused = entry.setdefault("confusedWith", [])
            for other in records:
                if other["id"] != record_id and not any(item["id"] == other["id"] for item in confused):
                    confused.append({"id": other["id"], "difference": other["difference"]})
    validate(entries)
    geometry_manifest = GEOMETRY_SOURCE / "manifest.json"
    geometry_by_id = {}
    render_by_id = {}
    geometry_pending = set()
    if geometry_manifest.exists():
        manifest = json.loads(geometry_manifest.read_text(encoding="utf-8"))
        geometry_pending={row['id'] for row in manifest.get('unsupportedEntries',[]) if row.get('reason','').startswith('CAD generation')}
        render_records = {record["id"]: record for record in manifest.get("renders", [])}
        source_by_id = {entry["id"]: entry for entry in entries}
        for record in manifest.get("entries", []):
            if record["id"] not in source_by_id:
                continue
            if not geometry_record_is_current(source_by_id[record["id"]], record, GEOMETRY_SOURCE / record["id"]):
                raise ValueError(f"{record['id']}: geometry evidence is stale or modified; run npm run build:geometry")
            stl = GEOMETRY_SOURCE / record["id"] / record["artifact"]
            is_surface = record.get("geometryKind") == "open-surface"
            topology_checked = (record.get("stlWatertight") is False
                                and record.get("brepSurfaceAreaMm2", 0) > 0
                                and record.get("stlSurfaceAreaMm2", 0) > 0) if is_surface else record.get("stlWatertight") is True
            if record.get("brepValid") and topology_checked and stl.is_file():
                geometry_by_id[record["id"]] = {
                    "status": "measured-cad-surface" if is_surface else "measured-cad-mesh",
                    "file": f"geometry/{record['id']}.stl",
                    "geometryKind": record.get("geometryKind", "solid"),
                    "brepBoundsMm": record["brepBoundsMm"],
                    "brepVolumeMm3": record["brepVolumeMm3"],
                    "brepSurfaceAreaMm2": record.get("brepSurfaceAreaMm2"),
                    "stlSurfaceAreaMm2": record.get("stlSurfaceAreaMm2"),
                    "stlWatertight": bool(record["stlWatertight"]),
                    "stlSha256": record["stlSha256"],
                    "sourceSha256": record["sourceSha256"],
                    "units": "mm",
                    "constructionNote": record.get("parameters", {}).get("construction"),
                    "assemblyState": record.get("parameters", {}).get("assembly state"),
                    "componentCount": (record.get("assembly") or {}).get("componentCount"),
                    "fitClearanceRangeMm": (
                        [record["parameters"]["minimum diametral clearance"], record["parameters"]["maximum diametral clearance"]]
                        if "minimum diametral clearance" in record.get("parameters", {}) else None
                    ),
                }
                (GEOMETRY_OUT).mkdir(parents=True, exist_ok=True)
                write_bytes_if_changed(GEOMETRY_OUT / f"{record['id']}.stl", stl.read_bytes())
                render = render_records.get(record["id"])
                rendered_image = GEOMETRY_SOURCE / record["id"] / "render" / "beauty.png"
                if render:
                    if not render_record_is_current(render, record, GEOMETRY_SOURCE / record["id"]):
                        raise ValueError(f"{record['id']}: render evidence is stale or modified; run npm run render:geometry")
                    render_by_id[record["id"]] = True
    for entry in entries:
        entry["cadModel"] = geometry_by_id.get(entry["id"])
        entry["geometryRender"] = render_by_id.get(entry["id"])
        entry["geometryExpected"] = bool(entry["cadModel"]) or entry['id'] in geometry_pending
        entry["illustrationStatus"] = illustration_status(entry)
    # Earlier experimental builds copied the same PNGs beside the SVGs. CAD
    # plates now embed the render data in the SVG so offline saving downloads
    # just one plate resource per term.
    redundant_renders = ROOT / "public" / "geometry-renders"
    if redundant_renders.exists():
        shutil.rmtree(redundant_renders)
    categories = []
    used = {e["category"] for e in entries}
    for category, (code, label) in CATEGORIES.items():
        count = sum(1 for entry in entries if entry["category"] == category or category in entry.get("relatedCategories", []))
        categories.append({"id": category, "code": code, "name": taxonomy_by_id[category]["name"], "count": count})
    DATA_OUT.parent.mkdir(parents=True, exist_ok=True)
    PLATES_OUT.mkdir(parents=True, exist_ok=True)
    status_counts = {}
    for entry in entries:
        status = entry["illustrationStatus"]
        status_counts[status] = status_counts.get(status, 0) + 1
    bbox_dimension_records = []
    for entry in entries:
        if not entry.get("cadModel") or not entry.get("geometryRender"):
            continue
        anchor_file = GEOMETRY_SOURCE / entry["id"] / "render" / "anchors.json"
        if not anchor_file.is_file():
            continue
        dimensions = matching_envelope_dimensions(entry, json.loads(anchor_file.read_text(encoding="utf-8")))
        if dimensions:
            bbox_dimension_records.append({"id": entry["id"], "dimensions": [{"axis": axis, "value": value, "sourceLabel": label} for axis, value, label in dimensions]})
    overlay_collisions = overlay_text_collision_report(entries)
    layout_report=ROOT/'pipeline/output/plate-layout-report.json'
    layout_report.parent.mkdir(parents=True,exist_ok=True)
    write_bytes_if_changed(layout_report,(json.dumps(overlay_collisions,indent=2)+'\n').encode())
    if not overlay_collisions["passed"]:
        raise ValueError(
            "CAD annotation collision validation failed: "
            f"{len(overlay_collisions['overlaps'])} text overlaps and "
            f"{len(overlay_collisions['geometryOverlaps'])} silhouette intersections; see {layout_report}"
        )
    coverage = {
        "schemaVersion": 1,
        "entryCount": len(entries),
        "counts": status_counts,
        "draftCount": sum(1 for entry in entries if entry.get("contentStatus") == "draft-imported"),
        "draftsAreClearlyMarked": True,
        "anchoredDimensionExamples": [
            entry_id for entry_id in ("bezel", "counterbore", "fillet", "stadium")
            if (GEOMETRY_SOURCE / entry_id / "render" / "anchors.json").is_file()
            and json.loads((GEOMETRY_SOURCE / entry_id / "render" / "anchors.json").read_text(encoding="utf-8")).get("namedProjectedAnchors")
        ],
        "measuredEnvelopeDimensionPlates": bbox_dimension_records,
        "cadDimensionCalloutPlates": [
            {"id": entry["id"], "kind": "named-feature" if entry["id"] in {"bezel", "counterbore", "fillet", "stadium"} else "measured-section-extents" if entry["category"] == "section" else "measured-flat-extents" if entry["category"] == "shape-2d" else "measured-model-extents"}
            for entry in entries
            if entry.get("cadModel")
            and entry.get("geometryRender")
            and (GEOMETRY_SOURCE / entry["id"] / "render" / "anchors.json").is_file()
        ],
        "measuredSectionPlates": [entry["id"] for entry in entries if entry.get("geometryRender") and json.loads((GEOMETRY_SOURCE / entry["id"] / "render/anchors.json").read_text()).get("sectionView")],
        "overlayTextCollisionChecks": overlay_collisions,
        "layoutTextChecks": validate_plate_text(entries),
        "notes": [
            "Only measured-cad-render entries include a dimension-checked CAD mesh and deterministic render.",
            "CAD envelope callouts are projected from independently measured BREP bounds; feature-specific anchors are available only where named model anchors exist.",
            "Procedural and feature schematics are explanatory illustrations; they do not certify the sample dimensions.",
            "Imported records remain drafts until a human reviews their names, dimensions and geometry.",
        ],
    }
    write_bytes_if_changed(COVERAGE_OUT, (json.dumps(coverage, ensure_ascii=False, indent=2) + "\n").encode("utf-8"))
    plates = {}
    for index,entry in enumerate(entries,1):
        try:plates[entry["id"]]=plate_svg(entry).encode("utf-8")
        except Exception as error:raise ValueError(f"{entry['id']}: plate composition failed: {error}") from error
        if index%100==0 or index==len(entries):print(f'Composed {index}/{len(entries)} plates',flush=True)
    from asset_budget import inspect_plate_budget
    budget = inspect_plate_budget(entries, plates)
    write_bytes_if_changed(ROOT / "public/data/asset-budget.json", (json.dumps(budget, indent=2) + "\n").encode())
    for entry in entries:
        entry["reviewFingerprint"] = review_fingerprint(entry, plates[entry["id"]])
    merge_review_state(entries)
    reference_library = yaml.safe_load((ROOT / "content/reference-library.yaml").read_text())
    for reference in reference_library['sources']:
        if not reference.get('url','').startswith('https://') or any(category not in CATEGORIES for category in reference['categories']):
            raise ValueError('Reference library contains an invalid URL or category')
    catalogue_json = (json.dumps({"categories": categories, "entries": entries, "referenceLibrary":reference_library, "lockingGroups": yaml.safe_load((ROOT / "content/locking-library.yaml").read_text())["groups"]}, ensure_ascii=False, indent=2) + "\n").encode("utf-8")
    write_bytes_if_changed(DATA_OUT, catalogue_json)
    write_bytes_if_changed(DATA_OUT.with_suffix(DATA_OUT.suffix + ".gz"), gzip.compress(catalogue_json, compresslevel=9, mtime=0))
    for entry in entries:
        write_bytes_if_changed(PLATES_OUT / f"{entry['id']}.svg", plates[entry["id"]])
    for asset in ("index.html", "styles.css", "app.js", "search.js", "manifest.webmanifest", "icon.svg"):
        write_bytes_if_changed(ROOT / "public" / asset, (ROOT / asset).read_bytes())
    write_bytes_if_changed(ROOT / "public" / "service-worker.js", service_worker_payload(catalogue_json))
    orphaned = [path for path in PLATES_OUT.glob("*.svg") if path.stem not in {entry["id"] for entry in entries}]
    for path in orphaned:
        path.unlink()
    print(f"Validated {len(entries)} entries in {len(used)} categories; wrote {len(entries)} deterministic SVG plates and {len(geometry_by_id)} measured CAD meshes.")


if __name__ == "__main__":
    main()
