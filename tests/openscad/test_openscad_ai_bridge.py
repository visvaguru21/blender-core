from blender_core.openscad.openscad_ai_bridge import validate_parameters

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
