#!/usr/bin/env python3
"""Validates build_spec.json against JSON Schema and verifies unapproved assumption constraints (Gate G1)."""

import argparse
import json
import os
import sys

try:
    import jsonschema
except ImportError:
    print("ERROR: jsonschema is not installed. Run: pip install jsonschema")
    sys.exit(1)


def load_json(filepath):
    with open(filepath, "r", encoding="utf-8") as f:
        return json.load(f)


def main():
    parser = argparse.ArgumentParser(description="Validate build_spec.json against schema and check assumption approvals (Gate G1).")
    parser.add_argument("spec_path", help="Path to build_spec.json file")
    parser.add_argument("--schema", help="Path to build_spec.schema.json", default=None)
    args = parser.parse_args()

    spec_file = args.spec_path
    if not os.path.exists(spec_file):
        print(f"ERROR: Spec file not found: {spec_file}")
        sys.exit(1)

    if args.schema:
        schema_file = args.schema
    else:
        # Default schema path relative to script directory
        script_dir = os.path.dirname(os.path.abspath(__file__))
        schema_file = os.path.join(script_dir, "..", "templates", "build_spec.schema.json")

    if not os.path.exists(schema_file):
        print(f"ERROR: Schema file not found: {schema_file}")
        sys.exit(1)

    spec_data = load_json(spec_file)
    schema_data = load_json(schema_file)

    # 1. Schema Validation
    validator = jsonschema.Draft7Validator(schema_data)
    errors = sorted(validator.iter_errors(spec_data), key=lambda e: e.path)

    schema_errors = []
    for err in errors:
        path = ".".join([str(p) for p in err.path]) if err.path else "root"
        schema_errors.append(f"Field '{path}': {err.message}")

    # 2. Check for Unapproved Assumptions
    unapproved_assumptions = []
    for idx, asm in enumerate(spec_data.get("assumptions", [])):
        if not asm.get("approved_by_user", False):
            unapproved_assumptions.append(f"Assumption [{asm.get('id', idx)}]: {asm.get('statement', '')}")

    # Check for unapproved ASSUMED dimensions
    for dim in spec_data.get("dimensions", []):
        if dim.get("confidence") == "ASSUMED" and not dim.get("approved_by_user", False):
            # Check if covered in assumptions list
            unapproved_assumptions.append(f"Assumed Dimension '{dim.get('name')}': {dim.get('value')} {dim.get('unit')} (unapproved)")

    passed = (len(schema_errors) == 0) and (len(unapproved_assumptions) == 0)

    report = {
        "gate": "G1",
        "spec_file": spec_file,
        "schema_errors_count": len(schema_errors),
        "schema_errors": schema_errors,
        "unapproved_assumptions_count": len(unapproved_assumptions),
        "unapproved_assumptions": unapproved_assumptions,
        "status": "PASS" if passed else "FAIL"
    }

    print(json.dumps(report, indent=2))
    sys.exit(0 if passed else 1)


if __name__ == "__main__":
    main()
