"""Context guard and error translation for resilient headless Blender execution.

Solves the common failure mode where `bpy.ops.*` calls fail with:
    RuntimeError: Operator bpy.ops.<category>.<op>.poll() failed, context is incorrect.
Provides safe mode switching, 3D viewport area/region resolution, and actionable error diagnosis.
"""

from __future__ import annotations

import re
from contextlib import contextmanager
from typing import Any, Dict, Optional


# Regex pattern to match valid Blender operator names (e.g., "mesh.primitive_cube_add")
OPERATOR_NAME_PATTERN = re.compile(r"^[a-z][a-z0-9_]*\.[a-z][a-z0-9_]*$")

# Mapping of operator category prefixes to typical required Blender area types
CATEGORY_AREA_MAP = {
    "node": "NODE_EDITOR",
    "uv": "IMAGE_EDITOR",
    "image": "IMAGE_EDITOR",
    "sequencer": "SEQUENCE_EDITOR",
    "graph": "GRAPH_EDITOR",
    "action": "DOPESHEET_EDITOR",
    "nla": "NLA_EDITOR",
    "text": "TEXT_EDITOR",
    "clip": "CLIP_EDITOR",
    "outliner": "OUTLINER",
    "properties": "PROPERTIES",
    "file": "FILE_BROWSER",
    # 3D Viewport operators:
    "mesh": "VIEW_3D",
    "object": "VIEW_3D",
    "curve": "VIEW_3D",
    "surface": "VIEW_3D",
    "armature": "VIEW_3D",
    "pose": "VIEW_3D",
    "sculpt": "VIEW_3D",
    "paint": "VIEW_3D",
    "gpencil": "VIEW_3D",
    "transform": "VIEW_3D",
    "view3d": "VIEW_3D",
}


def translate_blender_error(exc: Exception, operator_name: str = "", target_object: str = "") -> dict:
    """Translates cryptic Blender RuntimeError / ReferenceError exceptions into actionable recovery guidance.

    Args:
        exc: The caught Python exception.
        operator_name: The operator that failed (e.g. "mesh.bevel").
        target_object: The active or target object name, if known.

    Returns:
        A dict with code, error message, diagnosis, and actionable_recovery_steps.
    """
    raw_msg = str(exc)
    exc_type = type(exc).__name__
    diagnosis = "An unclassified Blender error occurred."
    recovery = []

    if "poll() failed, context is incorrect" in raw_msg:
        category = operator_name.split(".", 1)[0] if "." in operator_name else ""
        if category in ("mesh", "curve", "surface", "armature"):
            diagnosis = (
                f"Operator '{operator_name}' requires an active 3D Viewport and specific edit/object mode. "
                "The current context has no active object, or the object is in the wrong mode."
            )
            recovery = [
                f"Ensure target object '{target_object or '<object_name>'}' is selected and set active: "
                "bpy.context.view_layer.objects.active = obj; obj.select_set(True)",
                "If running a mesh editing operator, switch to EDIT mode: bpy.ops.object.mode_set(mode='EDIT')",
                "If running object transforms or modifiers, ensure mode is OBJECT: bpy.ops.object.mode_set(mode='OBJECT')",
                "Use blender_call with active_object parameter or use safe_operator_call."
            ]
        elif category == "transform":
            diagnosis = "Transform operator requires an active 3D Viewport with selected objects or vertices."
            recovery = [
                "Verify at least one object is selected: obj.select_set(True)",
                "If in Edit mode, ensure target vertices/edges/faces are selected."
            ]
        elif category == "node":
            diagnosis = "Node operator requires an open NODE_EDITOR area and an active material/compositor tree."
            recovery = [
                "Verify the object has an active material with use_nodes=True.",
                "Ensure node_tree is selected as active in bpy.context.space_data."
            ]
        else:
            diagnosis = f"Operator '{operator_name}' poll() check failed due to missing context preconditions."
            recovery = [
                f"Check Blender API documentation for '{operator_name}' poll() requirements.",
                "Ensure required editor area, active datablock, and mode are configured."
            ]
    elif "StructRNA of type Object has been removed" in raw_msg or "ReferenceError" in exc_type:
        diagnosis = "A Python reference points to a Blender datablock that was deleted or replaced in memory."
        recovery = [
            "Re-fetch the object reference from bpy.data.objects: obj = bpy.data.objects.get('name')",
            "Avoid holding references across operators that recreate or replace datablocks (e.g. modifier apply, booleans)."
        ]
    elif "Operator not found" in raw_msg or isinstance(exc, AttributeError):
        diagnosis = f"Operator '{operator_name}' is not registered or does not exist in this Blender version."
        recovery = [
            f"Check spelling of '{operator_name}'. Expected format: '<category>.<operator>'",
            "Verify addon or feature is enabled in Blender preferences if it belongs to an extension."
        ]

    return {
        "code": "CONTEXT_ERROR" if "poll() failed" in raw_msg else "BLENDER_ERROR",
        "exception_type": exc_type,
        "raw_message": raw_msg,
        "operator": operator_name,
        "target_object": target_object,
        "diagnosis": diagnosis,
        "actionable_recovery_steps": recovery,
    }


def ensure_mode(bpy_module: Any, target_mode: str = "OBJECT", active_object: Any = None) -> bool:
    """Safely transitions to the requested interaction mode without crashing if context is missing.

    Args:
        bpy_module: The `bpy` module reference.
        target_mode: Mode string (e.g. 'OBJECT', 'EDIT', 'SCULPT').
        active_object: Optional object to set as active before switching modes.

    Returns:
        True if mode transition succeeded or mode was already active; False otherwise.
    """
    if active_object is not None and hasattr(bpy_module.context, "view_layer"):
        try:
            bpy_module.context.view_layer.objects.active = active_object
            active_object.select_set(True)
        except Exception:
            pass

    curr_mode = "OBJECT"
    if active_object is not None and hasattr(active_object, "mode") and isinstance(active_object.mode, str):
        curr_mode = active_object.mode
    elif hasattr(bpy_module.context, "mode") and isinstance(bpy_module.context.mode, str):
        curr_mode = bpy_module.context.mode
    elif hasattr(bpy_module.context, "active_object") and hasattr(bpy_module.context.active_object, "mode"):
        mode_val = bpy_module.context.active_object.mode
        if isinstance(mode_val, str):
            curr_mode = mode_val

    target_mode_upper = target_mode.upper()
    if curr_mode == target_mode_upper or curr_mode.startswith(f"{target_mode_upper}_"):
        return True

    try:
        # Standard mode_set
        bpy_module.ops.object.mode_set(mode=target_mode_upper)
        return True
    except Exception:
        # Attempt fallback: switch to OBJECT mode first if currently in another mode
        try:
            bpy_module.ops.object.mode_set(mode="OBJECT")
            if target_mode_upper != "OBJECT":
                bpy_module.ops.object.mode_set(mode=target_mode_upper)
            return True
        except Exception:
            return False


@contextmanager
def safe_context_override(
    bpy_module: Any,
    required_area: str = "VIEW_3D",
    active_object: Any = None,
    mode: Optional[str] = None,
):
    """Context manager providing a safe window/area/region override for Blender operator execution.

    Handles headless/background mode and GUI sessions seamlessly.

    Args:
        bpy_module: The `bpy` module reference.
        required_area: Blender area type (default "VIEW_3D").
        active_object: Object to ensure is active and selected.
        mode: Optional mode to switch to ('OBJECT', 'EDIT', etc.).
    """
    # 1. Update view layer to synchronize scene changes
    try:
        bpy_module.context.view_layer.update()
    except Exception:
        pass

    # 2. Set active object if requested
    if active_object is not None:
        try:
            bpy_module.context.view_layer.objects.active = active_object
            active_object.select_set(True)
        except Exception:
            pass

    # 3. Handle mode switch if requested
    if mode is not None:
        ensure_mode(bpy_module, mode, active_object)

    # 4. Search for window, area, and region matching required_area
    wm = getattr(bpy_module.context, "window_manager", None)
    override_kwargs = {}

    if wm and hasattr(wm, "windows"):
        found = False
        for window in wm.windows:
            screen = getattr(window, "screen", None)
            if not screen:
                continue
            for area in screen.areas:
                if area.type == required_area:
                    for region in area.regions:
                        if region.type == "WINDOW":
                            override_kwargs = {
                                "window": window,
                                "screen": screen,
                                "area": area,
                                "region": region,
                            }
                            found = True
                            break
                    if found:
                        break
            if found:
                break

    # If active object is present, include in override
    if active_object is not None:
        override_kwargs["active_object"] = active_object
        override_kwargs["selected_objects"] = [active_object]
        override_kwargs["selected_editable_objects"] = [active_object]

    # 5. Execute with temp_override if supported and found
    cm = None
    if hasattr(bpy_module.context, "temp_override") and override_kwargs:
        try:
            cm = bpy_module.context.temp_override(**override_kwargs)
        except TypeError:
            cm = None

    if cm is not None:
        with cm:
            yield
    else:
        yield


def execute_operator_safe(
    bpy_module: Any,
    operator_name: str,
    args: Optional[Dict[str, Any]] = None,
    active_object_name: Optional[str] = None,
    mode: Optional[str] = None,
) -> Dict[str, Any]:
    """Executes a Blender operator with automatic context resolution and actionable error handling.

    Args:
        bpy_module: The `bpy` module reference.
        operator_name: Operator string without `bpy.ops.` (e.g. 'mesh.primitive_cube_add').
        args: Dictionary of keyword arguments for the operator.
        active_object_name: Name of the object that should be set active before execution.
        mode: Desired mode ('OBJECT', 'EDIT', etc.). If None, automatically inferred.

    Returns:
        Dict with "status": "success", "result": [...] on success, or raises BridgeError on failure.
    """
    if not isinstance(operator_name, str) or not OPERATOR_NAME_PATTERN.fullmatch(operator_name):
        raise ValueError(f"Invalid operator name: '{operator_name}'. Expected format: '<category>.<operator>'")

    category, op_id = operator_name.split(".", 1)
    args = args or {}

    try:
        category_obj = getattr(bpy_module.ops, category)
        op_callable = getattr(category_obj, op_id)
    except AttributeError as exc:
        raise ValueError(f"Operator not found: bpy.ops.{operator_name}") from exc

    required_area = CATEGORY_AREA_MAP.get(category, "VIEW_3D")

    # Resolve target object
    target_obj = None
    if active_object_name:
        target_obj = bpy_module.data.objects.get(active_object_name)
        if target_obj is None:
            raise ValueError(f"Target object '{active_object_name}' not found in bpy.data.objects.")

    # Infer mode if not explicitly provided
    if mode is None:
        if category in ("mesh", "curve", "armature") and not op_id.startswith("primitive_"):
            # Mesh editing operations usually require EDIT mode
            mode = "EDIT"
        elif category == "object":
            mode = "OBJECT"

    try:
        with safe_context_override(
            bpy_module,
            required_area=required_area,
            active_object=target_obj,
            mode=mode,
        ):
            res = op_callable(**args)

        result_values = set(res or {"FINISHED"})
        if "CANCELLED" in result_values:
            return {
                "status": "cancelled",
                "message": f"Operator '{operator_name}' was cancelled by Blender.",
                "result": sorted(result_values),
            }
        if "FINISHED" not in result_values:
            return {
                "status": "error",
                "message": f"Operator '{operator_name}' did not finish: {sorted(result_values)}",
                "result": sorted(result_values),
            }

        # Synchronize view layer after mutation
        try:
            bpy_module.context.view_layer.update()
        except Exception:
            pass

        return {"status": "success", "result": sorted(result_values)}

    except Exception as exc:
        diag = translate_blender_error(exc, operator_name=operator_name, target_object=active_object_name or "")
        raise RuntimeError(
            f"Blender operator '{operator_name}' failed: {diag['raw_message']}\n"
            f"Diagnosis: {diag['diagnosis']}\n"
            f"Recovery Steps: {'; '.join(diag['actionable_recovery_steps'])}"
        ) from exc

