"""Modifier-Legal Parameter Whitelist & Parameter Scope Definitions.

Defines safe parameters allowed at volume scope (modifier_part),
object scope, and global/project scope for Bambu Studio and compatible slicers.
"""

from typing import Dict, Any, Set, Tuple

# Safe parameter keys allowed at volume (modifier_part) scope in Bambu Studio / Slic3r
VOLUME_LEGAL_KEYS: Set[str] = {
    # Strength parameters
    "wall_loops",
    "sparse_infill_density",
    "sparse_infill_pattern",
    "top_shell_layers",
    "bottom_shell_layers",
    "top_surface_pattern",
    "bottom_surface_pattern",
    "infill_direction",
    "infill_wall_overlap",
    "minimum_sparse_infill_area",
    "wall_generator",
    "detect_thin_wall",
    # Quality / Surface
    "ironing_type",
    "ironing_flow",
    "ironing_spacing",
    # Speed parameters
    "outer_wall_speed",
    "inner_wall_speed",
    "sparse_infill_speed",
    "internal_solid_infill_speed",
    "top_surface_speed",
    # Line width (if supported at volume level)
    "line_width",
    "outer_wall_line_width",
    "inner_wall_line_width",
    "infill_line_width",
}

# Parameters strictly forbidden at volume level (must be object-level, global, or height-range)
NON_VOLUME_KEYS: Set[str] = {
    "layer_height",  # must be height-range or global
    "initial_layer_print_height",
    "brim_type",
    "brim_width",
    "raft_layers",
    "spiral_mode",
    "nozzle_diameter",
    "enable_support",  # object-level (use support_enforcer/blocker volumes instead)
    "support_type",
    "filament_type",
    "filament_density",
    "bed_temperature",
    "nozzle_temperature",
}

# Parameter type constraints and value formats
PARAM_FORMATS: Dict[str, str] = {
    "wall_loops": "int",
    "sparse_infill_density": "percent_str",  # e.g. "60%" or "15%"
    "sparse_infill_pattern": "enum:grid,gyroid,cubic,triangles,concentric,honeycomb,lightning,rectilinear,supportcubic,alignedrectilinear,stars",
    "top_shell_layers": "int",
    "bottom_shell_layers": "int",
    "top_surface_pattern": "enum:rectilinear,monotonic,monotonicline,alignedrectilinear,concentric,hilbertcurve,archimedeanchords,octagramspiral",
    "bottom_surface_pattern": "enum:rectilinear,monotonic,monotonicline,alignedrectilinear,concentric,hilbertcurve,archimedeanchords,octagramspiral",
    "infill_direction": "float",
    "infill_wall_overlap": "percent_str",
    "minimum_sparse_infill_area": "float",
    "wall_generator": "enum:classic,arachne",
    "detect_thin_wall": "enum:0,1",
    "ironing_type": "enum:no_ironing,top,topmost,all",
    "ironing_flow": "percent_str",
    "ironing_spacing": "float",
    "outer_wall_speed": "float",
    "inner_wall_speed": "float",
    "sparse_infill_speed": "float",
    "internal_solid_infill_speed": "float",
    "top_surface_speed": "float",
}


def validate_volume_parameter(key: str, value: Any) -> Tuple[bool, str]:
    """Validates whether a parameter key and value are legal at volume (modifier_part) scope.

    :param key: Parameter name
    :param value: Parameter value
    :return: (is_valid, error_or_warning_message)
    """
    if key in NON_VOLUME_KEYS:
        return False, f"Key '{key}' is NOT valid at volume scope (must be object/global or height-range)"

    if key not in VOLUME_LEGAL_KEYS:
        return False, f"Key '{key}' is not recognized in modifier-legal parameter whitelist"

    # Value format check
    fmt = PARAM_FORMATS.get(key, "")
    val_str = str(value).strip()

    if fmt == "int":
        try:
            v_int = int(val_str)
            if v_int < 0:
                return False, f"Value for '{key}' must be non-negative integer, got {val_str}"
        except ValueError:
            return False, f"Value for '{key}' must be an integer, got {val_str}"

    elif fmt == "percent_str":
        clean_str = val_str.rstrip("%")
        try:
            pct = float(clean_str)
            if pct < 0 or pct > 100:
                return False, f"Percentage for '{key}' must be between 0% and 100%, got {val_str}"
        except ValueError:
            return False, f"Value for '{key}' must be a percentage string (e.g. '50%'), got {val_str}"

    elif fmt.startswith("enum:"):
        allowed = [x.strip() for x in fmt.split("enum:")[1].split(",")]
        if val_str.lower() not in allowed:
            return False, f"Value '{val_str}' for '{key}' must be one of: {allowed}"

    return True, ""


def format_volume_value(key: str, value: Any) -> str:
    """Formats a parameter value string correctly for Bambu Studio config serialization.

    :param key: Parameter key
    :param value: Raw Python value
    :return: String value for XML/JSON serialization
    """
    if key == "sparse_infill_density":
        if isinstance(value, (int, float)):
            pct = value if value > 1.0 else value * 100.0
            return f"{int(round(pct))}%"
        val_str = str(value).strip()
        return val_str if val_str.endswith("%") else f"{val_str}%"

    if key == "infill_wall_overlap" or key == "ironing_flow":
        val_str = str(value).strip()
        return val_str if val_str.endswith("%") else f"{val_str}%"

    return str(value).strip()
