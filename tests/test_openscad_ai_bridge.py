import pytest
from blender_core.openscad.openscad_ai_bridge import parse_ai_response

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
