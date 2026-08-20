"""Strategy Synthesis Engine.

Synthesizes concrete slicer parameter sets and modifier definitions from
segmented zones, profile selection, and budget constraints.
"""

from typing import List, Dict, Any, Optional
import numpy as np

from tools.print_opt.strategy.profiles import STRATEGY_MATRICES, PROFILE_WEIGHTS
from tools.print_opt.bambu.keys import format_volume_value


def synthesize_strategy(
    zones: List[Dict[str, Any]],
    profile: str = "functional-structural",
    budget: Optional[Dict[str, Any]] = None,
    line_width_mm: float = 0.42,
    layer_height_mm: float = 0.20
) -> Dict[str, Any]:
    """Synthesizes modifier volume configurations and global overrides.

    :param zones: List of zone dicts from zoning/segment.py
    :param profile: Target profile name
    :param budget: Optional dict with 'max_time_s' and 'max_filament_g'
    :param line_width_mm: Nozzle line width in mm
    :param layer_height_mm: Base layer height in mm
    :return: Plan dict with modifiers, global_overrides, height_ranges, and rationales
    """
    if profile not in STRATEGY_MATRICES:
        profile = "functional-structural"

    matrix = STRATEGY_MATRICES[profile]
    weights = PROFILE_WEIGHTS.get(profile, PROFILE_WEIGHTS["functional-structural"])
    budget = budget or {}

    modifiers = []
    global_overrides = dict(matrix.get("global", {}))
    height_ranges = []

    # If the part is thin-walled or low-solidity, optimize global wall loops and speeds
    is_thin_walled = any(z.get("type") == "thin_wall" for z in zones)
    if is_thin_walled:
        global_overrides["wall_loops"] = 2
        global_overrides["detect_thin_wall"] = 1
        global_overrides["top_shell_layers"] = 3
        global_overrides["bottom_shell_layers"] = 3
        global_overrides["outer_wall_speed"] = 200
        global_overrides["inner_wall_speed"] = 300
        global_overrides["sparse_infill_speed"] = 300
        global_overrides["enable_support"] = 0

    # Only create regional 3D modifier volumes for localized structural regions, NOT global boundaries
    LOCAL_MODIFIER_ZONE_TYPES = {"fastener", "neck", "bulk_interior"}

    # Map zones to modifier definitions
    for zone in zones:
        z_type = zone["type"]
        z_id = zone["id"]

        if z_type in LOCAL_MODIFIER_ZONE_TYPES and z_type in matrix:
            params = dict(matrix[z_type])

            # Format param values for 3MF
            formatted_params = {}
            for k, v in params.items():
                formatted_params[k] = format_volume_value(k, v)

            # Assign modifier shape from zone bounds
            bounds = zone.get("bounds", {})
            shape = bounds.get("shape", "box")

            rationale = _generate_modifier_rationale(z_type, formatted_params)

            modifiers.append({
                "id": f"mod_{z_id}",
                "zone_id": z_id,
                "zone_type": z_type,
                "shape": shape,
                "center": zone.get("center", [0.0, 0.0, 0.0]),
                "bounds": bounds,
                "params": formatted_params,
                "type": "modifier_part",
                "criticality": zone.get("criticality", 0.5),
                "rationale": rationale
            })

    # For decorative draft profile, add layer height range optimization
    if profile == "decorative-draft":
        height_ranges.append({
            "min_z": 0.0,
            "max_z": 1000.0,
            "layer_height": 0.28,
            "rationale": "Coarse 0.28mm layer height for draft speed optimization"
        })

    return {
        "profile": profile,
        "profile_weights": weights,
        "budget": budget,
        "global_overrides": global_overrides,
        "modifiers": modifiers,
        "height_ranges": height_ranges,
        "modifier_count": len(modifiers),
        "target_machine": "Bambu Lab P1S (0.4mm nozzle)",
    }


def _generate_modifier_rationale(zone_type: str, params: Dict[str, Any]) -> str:
    parts = []
    if "wall_loops" in params:
        parts.append(f"{params['wall_loops']} wall loops")
    if "sparse_infill_density" in params:
        pattern = params.get("sparse_infill_pattern", "")
        parts.append(f"{params['sparse_infill_density']} {pattern} infill".strip())

    if zone_type == "fastener":
        return f"Reinforce fastener collar against pull-through and shear ({', '.join(parts)})"
    elif zone_type == "neck":
        return f"Strengthen mechanical bottleneck cross-section ({', '.join(parts)})"
    elif zone_type == "stress_riser":
        return f"Disperse stress concentration at sharp internal corner ({', '.join(parts)})"
    elif zone_type == "bulk_interior":
        return f"Lighten non-critical core interior to save print time and material ({', '.join(parts)})"
    elif zone_type == "cosmetic":
        return f"Preserve smooth outer surface aesthetics ({', '.join(parts)})"
    return f"Zone optimization ({', '.join(parts)})"
