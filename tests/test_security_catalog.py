import pytest
from blender_core.paramacraft.catalog import TemplateCatalog

def test_ast_literal_eval_security_fix():
    catalog = TemplateCatalog()
    # Test that we can parse python template properly without eval running arbitrary code
    code = """
params = {}
params.get("safe_val", 123)
params.get("string_val", 'hello')
params.get("bool_val", True)
params.get("dangerous", "malicious_string_not_eval")
"""
    try:
        meta = catalog._parse_python_template(
            template_id="test_injection",
            name="Test",
            filename="test.py",
            code=code,
            description="Test",
            category="Test",
            tags=["test"]
        )
    except Exception as e:
        pytest.fail(f"Parsing failed with exception: {e}")

    # Check that safe params are parsed correctly
    p_safe = next((p for p in meta.parameters if p.name == "safe_val"), None)
    assert p_safe is not None
    assert p_safe.default == 123

    p_str = next((p for p in meta.parameters if p.name == "string_val"), None)
    assert p_str is not None
    assert p_str.default == "hello"

    p_bool = next((p for p in meta.parameters if p.name == "bool_val"), None)
    assert p_bool is not None
    assert p_bool.default is True

    p_danger = next((p for p in meta.parameters if p.name == "dangerous"), None)
    assert p_danger is not None
    assert p_danger.default == "malicious_string_not_eval"
