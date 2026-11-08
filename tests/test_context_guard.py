"""Unit tests for blender_core.mcp.context_guard."""

import unittest
from unittest.mock import MagicMock, patch

from blender_core.mcp.context_guard import (
    OPERATOR_NAME_PATTERN,
    ensure_mode,
    execute_operator_safe,
    safe_context_override,
    translate_blender_error,
)


class TestContextGuard(unittest.TestCase):
    def test_operator_name_regex(self):
        self.assertTrue(OPERATOR_NAME_PATTERN.fullmatch("mesh.primitive_cube_add"))
        self.assertTrue(OPERATOR_NAME_PATTERN.fullmatch("object.modifier_apply"))
        self.assertTrue(OPERATOR_NAME_PATTERN.fullmatch("node.select_all"))
        self.assertFalse(OPERATOR_NAME_PATTERN.fullmatch("bpy.ops.mesh.cube"))
        self.assertFalse(OPERATOR_NAME_PATTERN.fullmatch("invalid"))
        self.assertFalse(OPERATOR_NAME_PATTERN.fullmatch("123.test"))

    def test_translate_blender_poll_error(self):
        exc = RuntimeError("Operator bpy.ops.mesh.bevel.poll() failed, context is incorrect")
        diag = translate_blender_error(exc, operator_name="mesh.bevel", target_object="Cube")
        self.assertEqual(diag["code"], "CONTEXT_ERROR")
        self.assertEqual(diag["target_object"], "Cube")
        self.assertTrue(len(diag["actionable_recovery_steps"]) > 0)
        self.assertTrue(any("Cube" in step for step in diag["actionable_recovery_steps"]))
        self.assertTrue(any("EDIT mode" in step for step in diag["actionable_recovery_steps"]))

    def test_translate_reference_error(self):
        exc = ReferenceError("StructRNA of type Object has been removed")
        diag = translate_blender_error(exc, operator_name="object.delete")
        self.assertEqual(diag["code"], "BLENDER_ERROR")
        self.assertIn("deleted or replaced", diag["diagnosis"])
        self.assertTrue(any("bpy.data.objects.get" in step for step in diag["actionable_recovery_steps"]))

    def test_ensure_mode_already_matching(self):
        mock_bpy = MagicMock()
        mock_bpy.context.mode = "OBJECT"
        res = ensure_mode(mock_bpy, "OBJECT")
        self.assertTrue(res)
        mock_bpy.ops.object.mode_set.assert_not_called()

    def test_ensure_mode_switching(self):
        mock_bpy = MagicMock()
        mock_bpy.context.mode = "OBJECT"
        res = ensure_mode(mock_bpy, "EDIT")
        self.assertTrue(res)
        mock_bpy.ops.object.mode_set.assert_called_with(mode="EDIT")

    def test_safe_context_override_fallback(self):
        mock_bpy = MagicMock()
        del mock_bpy.context.temp_override  # Simulate older or fallback environment
        with safe_context_override(mock_bpy, "VIEW_3D"):
            pass  # Should not raise exception

    def test_execute_operator_safe_invalid_name(self):
        mock_bpy = MagicMock()
        with self.assertRaises(ValueError) as ctx:
            execute_operator_safe(mock_bpy, "invalid_name")
        self.assertIn("Invalid operator name", str(ctx.exception))

    def test_execute_operator_safe_success(self):
        mock_bpy = MagicMock()
        mock_bpy.ops.mesh.primitive_cube_add.return_value = {"FINISHED"}
        res = execute_operator_safe(mock_bpy, "mesh.primitive_cube_add", {"size": 2.0})
        self.assertEqual(res["status"], "success")
        self.assertEqual(res["result"], ["FINISHED"])


if __name__ == "__main__":
    unittest.main()
