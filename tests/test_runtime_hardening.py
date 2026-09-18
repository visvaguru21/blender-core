import os
import sys
from pathlib import Path
import pytest

from blender_core.runtime.security import (
    bounded_content_length,
    CommandPolicy,
    CommandPolicyError,
    WorkspacePathError,
    default_command_policy,
    resolve_in_scope,
    run_command_in_policy,
    token_is_authorized,
)
from blender_core.paramacraft.catalog import TemplateCatalog


def test_command_policy_allowlist_and_rejection():
    policy = CommandPolicy(allowed_executables=["python3", sys.executable])

    # Allowlisted execution
    result = policy.run([sys.executable, "-c", "print('hello')"])
    assert result.returncode == 0
    assert "hello" in result.stdout

    # Non-allowlisted command
    with pytest.raises(CommandPolicyError):
        policy.run(["rm", "-rf", "/tmp"])

    # Empty command
    with pytest.raises(CommandPolicyError):
        policy.run([])


def test_command_policy_rejects_lookalike_absolute_executable(tmp_path: Path):
    fake = tmp_path / "python3"
    fake.write_text("not an executable", encoding="utf-8")
    policy = CommandPolicy(allowed_executables=["python3"])
    with pytest.raises(CommandPolicyError):
        policy.validate([str(fake), "-c", "print('unsafe')"])


def test_default_command_policy_includes_standard_cad():
    policy = default_command_policy()
    assert sys.executable in policy._allowed or "python3" in policy._allowed
    assert "openscad" in policy._allowed
    assert "blender" in policy._allowed
    assert "BambuStudio" in policy._allowed

    # Can run python
    res = run_command_in_policy([sys.executable, "-c", "import sys; print(sys.version_info.major)"])
    assert res.returncode == 0
    assert "3" in res.stdout


def test_workspace_resolve_in_scope_traversal_detection(tmp_path: Path):
    root = tmp_path / "workspace"
    root.mkdir()
    inside = root / "valid" / "file.stl"
    inside.parent.mkdir()
    inside.write_text("dummy")

    # Valid inside path
    resolved = resolve_in_scope(root, inside, must_exist=True)
    assert resolved == inside.resolve()

    # Traversal escape
    with pytest.raises(WorkspacePathError):
        resolve_in_scope(root, Path("../outside.stl"))


def test_dashboard_authentication_and_request_body_bounds():
    token = "test-token"
    assert token_is_authorized({"X-Blender-Core-Token": token}, token)
    assert token_is_authorized({"Authorization": "Bearer " + token}, token)
    assert not token_is_authorized({}, token)
    assert not token_is_authorized({"X-Blender-Core-Token": "wrong"}, token)
    assert not token_is_authorized({"X-Blender-Core-Token": token}, None)

    assert bounded_content_length({"Content-Length": "12"}, 12, True) == 12
    with pytest.raises(OverflowError):
        bounded_content_length({"Content-Length": "13"}, 12, True)
    with pytest.raises(ValueError):
        bounded_content_length({"Transfer-Encoding": "chunked"}, 12, True)


def test_template_catalog_id_validation_and_traversal_rejection(tmp_path: Path):
    user_dir = tmp_path / "custom_templates"
    catalog = TemplateCatalog(user_dir=str(user_dir))

    # Invalid template ID with traversal characters
    with pytest.raises(ValueError):
        catalog.save_template(
            template_id="../../bad_template",
            name="Exploit",
            engine="openscad",
            code="cube(10);",
        )

    # Valid template ID
    meta = catalog.save_template(
        template_id="custom_bracket",
        name="Custom Bracket",
        engine="openscad",
        code="cube(20);",
    )
    assert meta.id == "custom_bracket"
    src_path = catalog.get_template_source_path("custom_bracket")
    assert src_path is not None
    assert os.path.exists(src_path)
    assert str(Path(src_path).resolve()).startswith(str(user_dir.resolve()))
