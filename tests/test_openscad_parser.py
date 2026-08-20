import pytest
from blender_core.openscad.openscad_parser import _parse_annotation

def test_parse_annotation():
    assert _parse_annotation("just a description", "number") == {"description": "just a description"}
    assert _parse_annotation("[1:10]", "number") == {"range": [1, 10], "input_type": "slider"}
    assert _parse_annotation("[invalid", "number") == {}
    assert _parse_annotation("", "number") == {}
    assert _parse_annotation("[1:10] extra text", "number") == {"range": [1, 10], "input_type": "slider", "description": "extra text"}
