"""
Spec validation for blender-core.

Validates part specs against part_spec.schema.json using jsonschema.
"""

import os
import json
from typing import Any, Dict, List, Tuple

try:
    import jsonschema
    from jsonschema import Draft7Validator, ValidationError
    _HAS_JSONSCHEMA = True
except ImportError:
    _HAS_JSONSCHEMA = False


def _schema_path() -> str:
    return os.path.join(os.path.dirname(__file__), "part_spec.schema.json")


def load_schema() -> Dict[str, Any]:
    with open(_schema_path(), "r", encoding="utf-8") as f:
        return json.load(f)


def validate_spec(spec: Dict[str, Any]) -> Tuple[bool, List[str]]:
    """
    Validate a part spec dict against the shared schema.

    Returns:
        (ok, errors) where ok is True if valid, and errors is a list of messages.
    """
    if not _HAS_JSONSCHEMA:
        return False, ["jsonschema not installed; cannot validate spec."]

    schema = load_schema()
    errors: List[str] = []

    validator = Draft7Validator(schema)
    for error in validator.iter_errors(spec):
        path = ".".join(str(p) for p in error.absolute_path) or "(root)"
        errors.append(f"{path}: {error.message}")

    # Additional semantic checks
    if "clearances" in spec:
        c = spec["clearances"]
        if c.get("screw_clearance_mm", 0) < 0:
            errors.append("clearances.screw_clearance_mm must be >= 0")
        if c.get("press_fit_mm", 0) < 0:
            errors.append("clearances.press_fit_mm must be >= 0")
        if c.get("sliding_fit_mm", 0) < 0:
            errors.append("clearances.sliding_fit_mm must be >= 0")

    if "printer" in spec:
        p = spec["printer"]
        if p.get("nozzle_mm", 0) <= 0:
            errors.append("printer.nozzle_mm must be > 0")
        bed = p.get("bed_mm")
        if bed and (len(bed) != 3 or any(b <= 0 for b in bed)):
            errors.append("printer.bed_mm must be an array of 3 positive integers")

    return len(errors) == 0, errors


def validate_spec_file(path: str) -> Tuple[bool, List[str]]:
    """Validate a spec JSON file on disk."""
    with open(path, "r", encoding="utf-8") as f:
        spec = json.load(f)
    return validate_spec(spec)
