#!/usr/bin/env python3
"""Checks Bambu Lab P1S design-for-additive-manufacturing (DFAM) printability constraints (Gate G4) using model_qa."""

import argparse
import json
import os
import sys

try:
    from model_qa import check_p1s_printability
    MODEL_QA_AVAILABLE = True
except ImportError:
    MODEL_QA_AVAILABLE = False


def main():
    parser = argparse.ArgumentParser(description="Check P1S 3D printability (Gate G4).")
    parser.add_argument("path", help="Path to mesh file or directory containing model.stl")
    args = parser.parse_args()

    if not MODEL_QA_AVAILABLE:
        print("ERROR: model_qa package is missing. Install with: pip install -e tools/model_qa")
        sys.exit(1)

    target_path = args.path
    if os.path.isdir(target_path):
        for candidate in ["model.stl", "model.3mf", "part.stl"]:
            cp = os.path.join(target_path, candidate)
            if os.path.exists(cp):
                target_path = cp
                break

    if not os.path.exists(target_path) or os.path.isdir(target_path):
        print(f"ERROR: Mesh file not found at {target_path}")
        sys.exit(1)

    result = check_p1s_printability(target_path)
    print(json.dumps(result, indent=2))
    sys.exit(0 if result["overall"] == "PASS" else 1)


if __name__ == "__main__":
    main()
