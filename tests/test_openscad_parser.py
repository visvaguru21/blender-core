import pytest
from blender_core.openscad.openscad_parser import (
    _parse_annotation,
    _parse_range_annotation,
    _parse_dropdown_annotation,
)

def test_parse_range_annotation():
    # Simple range
    res = _parse_range_annotation("1:10")
    assert res == {"range": [1, 10], "input_type": "slider"}

    # Range with float
    res = _parse_range_annotation("-2.5:3.14")
    assert res == {"range": [-2.5, 3.14], "input_type": "slider"}

    # Stepped range
    res = _parse_range_annotation("1:0.5:10")
    assert res == {"range": [1, 10], "step": 0.5, "input_type": "slider"}

    # Invalid range format
    res = _parse_range_annotation("1:2:3:4")
    assert res is None


def test_parse_dropdown_annotation():
    # Plain dropdown
    res = _parse_dropdown_annotation("10, 20, 30")
    assert res == {
        "options": [
            {"value": 10, "label": "10"},
            {"value": 20, "label": "20"},
            {"value": 30, "label": "30"},
        ],
        "input_type": "dropdown",
    }

    # Dropdown with labels
    res = _parse_dropdown_annotation("1:Small, 2:Medium, 3:Large")
    assert res == {
        "options": [
            {"value": 1, "label": "Small"},
            {"value": 2, "label": "Medium"},
            {"value": 3, "label": "Large"},
        ],
        "input_type": "dropdown",
    }

    # Mixed dropdown with and without labels
    res = _parse_dropdown_annotation("1:Small, 2, 3:Large")
    assert res == {
        "options": [
            {"value": 1, "label": "Small"},
            {"value": 2, "label": "2"},
            {"value": 3, "label": "Large"},
        ],
        "input_type": "dropdown",
    }

    # Not a dropdown (single item without colon)
    res = _parse_dropdown_annotation("JustText")
    assert res is None


def test_parse_annotation():
    # Full annotation parsing: Range + Description
    res = _parse_annotation("[1:10] A description", "number")
    assert res == {
        "range": [1, 10],
        "input_type": "slider",
        "description": "A description"
    }

    # Full annotation parsing: Dropdown
    res = _parse_annotation("[10, 20] Sizes", "number")
    assert res == {
        "options": [
            {"value": 10, "label": "10"},
            {"value": 20, "label": "20"}
        ],
        "input_type": "dropdown",
        "description": "Sizes"
    }

    # Just description, no brackets
    res = _parse_annotation("Just a simple text", "number")
    assert res == {"description": "Just a simple text"}
