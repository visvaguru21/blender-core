"""Resources and strict-validation checks that must also pass from a wheel."""

from __future__ import annotations

from importlib import resources

import pytest

from blender_core.runtime.schema import (
    CONTRACT_NAMES,
    ContractValidationError,
    load_schema,
    validate_contract,
)


def test_runtime_schemas_and_product_data_are_package_resources():
    package = resources.files("blender_core")
    expected = [
        "runtime/schemas/task_state.schema.json",
        "runtime/schemas/gate_result.schema.json",
        "spec/part_spec.schema.json",
        "data/design-rules.json",
        "paramacraft/templates/desk_organizer.scad",
        "paramacraft/web/index.html",
    ]
    for relative_path in expected:
        assert package.joinpath(relative_path).is_file(), relative_path
    for contract_name in CONTRACT_NAMES:
        assert load_schema(contract_name)["type"] == "object"


def test_runtime_contract_validation_is_strict():
    invalid_gate = {
        "schema_version": "1.0",
        "gate_id": None,
        "requirement_id": "width",
        "result": "PASS",
        "evidence_ids": ["evidence-1"],
        "evaluator": "test",
        "measurement_method": "fixture",
        "tolerances": {},
        "required": True,
        "evaluated_at": "2026-09-18T00:00:00+00:00",
    }
    with pytest.raises(ContractValidationError):
        validate_contract("gate_result", invalid_gate)
