"""Load and validate the JSON schemas that define runtime contract versions."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict, Iterable, List, Tuple

try:
    from jsonschema import Draft7Validator
except ImportError:  # The runtime still performs the important local checks.
    Draft7Validator = None


SCHEMA_DIR = Path(__file__).with_name("schemas")
CONTRACT_NAMES = (
    "task_state",
    "task_event",
    "capability",
    "evidence",
    "artifact_manifest",
    "failure_record",
    "conversion_report",
    "gate_result",
)


class ContractValidationError(ValueError):
    """Raised when a persisted runtime contract does not match its schema."""


def schema_path(contract_name: str) -> Path:
    if contract_name not in CONTRACT_NAMES:
        raise KeyError("Unknown runtime contract: {0}".format(contract_name))
    return SCHEMA_DIR / "{0}.schema.json".format(contract_name)


def load_schema(contract_name: str) -> Dict[str, Any]:
    with schema_path(contract_name).open("r", encoding="utf-8") as schema_file:
        return json.load(schema_file)


def validate_contract(contract_name: str, value: Any) -> None:
    """Validate a serialised contract without making jsonschema mandatory.

    The fallback deliberately enforces top-level required fields and the schema
    version.  Projects that install ``jsonschema`` also receive full Draft 7
    validation, matching the existing PartSpec validator.
    """
    data = value.to_dict() if hasattr(value, "to_dict") else value
    if not isinstance(data, dict):
        raise ContractValidationError("{0} must be an object".format(contract_name))
    schema = load_schema(contract_name)
    missing = [name for name in schema.get("required", []) if name not in data]
    if missing:
        raise ContractValidationError(
            "{0} missing required fields: {1}".format(contract_name, ", ".join(missing))
        )
    if data.get("schema_version") != schema["properties"]["schema_version"]["const"]:
        raise ContractValidationError(
            "{0} has unsupported schema_version {1!r}".format(
                contract_name, data.get("schema_version")
            )
        )
    if Draft7Validator is None:
        return
    errors = sorted(Draft7Validator(schema).iter_errors(data), key=lambda error: list(error.path))
    if errors:
        formatted = []
        for error in errors:
            path = ".".join(str(item) for item in error.absolute_path) or "(root)"
            formatted.append("{0}: {1}".format(path, error.message))
        raise ContractValidationError("; ".join(formatted))


def validate_all(contracts: Iterable[Tuple[str, Any]]) -> List[str]:
    """Return validation errors for a collection without dropping any result."""
    errors: List[str] = []
    for name, value in contracts:
        try:
            validate_contract(name, value)
        except ContractValidationError as error:
            errors.append("{0}: {1}".format(name, error))
    return errors
