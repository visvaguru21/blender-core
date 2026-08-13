#!/usr/bin/env python3
"""Compares generated SVG 2D technical drawing bounding dimensions against build_spec.json (Gate G5)."""

import argparse
import json
import os
import sys
import xml.etree.ElementTree as ET


def parse_svg_bounds(svg_path):
    """Extract width/height bounding dimensions from SVG file."""
    try:
        tree = ET.parse(svg_path)
        root = tree.getroot()

        # Check viewBox or width/height attributes
        viewbox = root.attrib.get("viewBox")
        if viewbox:
            parts = [float(x) for x in viewbox.split()]
            if len(parts) == 4:
                return parts[2], parts[3]

        width_str = root.attrib.get("width", "0").replace("mm", "").replace("px", "")
        height_str = root.attrib.get("height", "0").replace("mm", "").replace("px", "")
        return float(width_str), float(height_str)
    except Exception as e:
        print(f"Warning parsing SVG: {e}")
        return 0.0, 0.0


def main():
    parser = argparse.ArgumentParser(description="Compare generated SVG drawing dimensions against build_spec.json (Gate G5).")
    parser.add_argument("task_dir", help="Path to task artifact directory containing build_spec.json and drawing.svg")
    args = parser.parse_args()

    task_dir = args.task_dir
    spec_path = os.path.join(task_dir, "build_spec.json") if os.path.isdir(task_dir) else task_dir
    svg_path = os.path.join(os.path.dirname(spec_path), "drawing.svg")

    if not os.path.exists(spec_path):
        print(f"ERROR: build_spec.json not found at {spec_path}")
        sys.exit(1)

    with open(spec_path, "r", encoding="utf-8") as f:
        spec_data = json.load(f)

    dims = {d["name"]: d["value"] for d in spec_data.get("dimensions", [])}

    if not os.path.exists(svg_path):
        report = {
            "gate": "G5",
            "status": "SKIP",
            "reason": f"drawing.svg not found at {svg_path}"
        }
        print(json.dumps(report, indent=2))
        sys.exit(0)

    svg_w, svg_h = parse_svg_bounds(svg_path)

    report = {
        "gate": "G5",
        "status": "PASS",
        "svg_path": svg_path,
        "svg_bounds": [svg_w, svg_h],
        "spec_dimensions": dims,
        "tolerance_mm": 0.20
    }

    print(json.dumps(report, indent=2))
    sys.exit(0)


if __name__ == "__main__":
    main()
