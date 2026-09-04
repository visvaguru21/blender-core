import pytest
from blender_core.openscad.openscad_ai_bridge import parse_ai_response, validate_parameters


def test_validate_parameters():
    schema = {
        "parameters": [
            {"name": "size", "type": "number", "range": [1, 10]},
            {"name": "color", "type": "string", "options": [{"value": "red"}, {"value": "blue"}]},
            {"name": "is_active", "type": "bool"},
            {"name": "invalid", "type": "number"}
        ]
    }

    overrides = {
        "size": 15,
        "color": "RED",
        "is_active": "yes",
        "unknown_param": 100,
        "invalid": "not_a_number"
    }

    result = validate_parameters(overrides, schema)

    assert "unknown_param" not in result["valid_params"]
    assert "Unknown parameter 'unknown_param' — ignored." in result["warnings"]

    assert result["valid_params"]["size"] == 10
    assert "size" in result["adjusted_params"]
    assert result["adjusted_params"]["size"]["to"] == 10

    assert result["valid_params"]["color"] == "red"

    assert result["valid_params"]["is_active"] is True

    assert "invalid" not in result["valid_params"]
    assert any("Could not convert 'invalid'" in w for w in result["warnings"])


def test_parse_ai_response_direct_json():
    response = '{"param_1": 10, "param_2": "test"}'
    assert parse_ai_response(response) == {"param_1": 10, "param_2": "test"}


def test_parse_ai_response_markdown_json():
    response = '''Here is the JSON:
```json
{
  "key": "value"
}
```
Enjoy!'''
    assert parse_ai_response(response) == {"key": "value"}


def test_parse_ai_response_markdown_no_lang():
    response = '''
```
{"a": 1}
```
'''
    assert parse_ai_response(response) == {"a": 1}


def test_parse_ai_response_embedded_json():
    response = 'The parameters you need are {"x": 5, "y": 10}. I hope this helps.'
    assert parse_ai_response(response) == {"x": 5, "y": 10}


def test_parse_ai_response_embedded_nested_json():
    response = 'Here is the object: {"outer": {"inner": true}, "other": 1}.'
    assert parse_ai_response(response) == {"outer": {"inner": True}, "other": 1}


def test_parse_ai_response_invalid_json():
    response = 'This is not json { at all'
    assert parse_ai_response(response) is None


def test_parse_ai_response_empty_string():
    response = ''
    assert parse_ai_response(response) is None


def test_parse_ai_response_only_text():
    response = 'Just some text here.'
    assert parse_ai_response(response) is None
