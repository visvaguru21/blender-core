#!/usr/bin/env python3
"""Inspects mesh topology and bounding box metrics (Gates G2 & G3) using model_qa package, emitting validation_report.json."""

import argparse
import json
import os
import sys

try:
    from model_qa import inspect_topology, build_validation_report
    MODEL_QA_AVAILABLE = True
except ImportError:
    MODEL_QA_AVAILABLE = False


def main():
    parser = argparse.ArgumentParser(description="Inspect mesh file (STL/3MF) for Gates G2 (Dimensional) and G3 (Topological).")
    parser.add_argument("path", help="Path to mesh file or directory containing model.stl")
    parser.add_argument("--outdir", help="Directory to write validation_report.json", default=None)
    args = parser.parse_args()

    if not MODEL_QA_AVAILABLE:
        print("ERROR: model_qa package is missing. Install with: pip install -e tools/model_qa")
        sys.exit(1)

    target_path = args.path
    if os.path.isdir(target_path):
        for candidate in ["model.stl", "model.3mf", "part.stl", "part.3mf"]:
            cp = os.path.join(target_path, candidate)
            if os.path.exists(cp):
                target_path = cp
                break

    if not os.path.exists(target_path) or os.path.isdir(target_path):
        print(f"ERROR: Mesh file not found at {target_path}")
        sys.exit(1)

    task_id = os.path.basename(os.path.dirname(os.path.abspath(target_path)))
    report = build_validation_report(task_id, target_path)

    outdir = args.outdir if args.outdir else os.path.dirname(os.path.abspath(target_path))
    report_path = os.path.join(outdir, "validation_report.json")
    with open(report_path, "w", encoding="utf-8") as f:
        json.dump(report, f, indent=2)

    print(json.dumps(report, indent=2))
    sys.exit(0 if report["overall"] == "PASS" else 1)


if __name__ == "__main__":
    main()
