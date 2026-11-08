"""Pure-Python contract shared by Blender generation and export verification."""

import math
from copy import deepcopy

PRESETS = {
    "pebble": {"rows": 1, "columns": 1, "outline": "pill", "color": (0.12, 0.49, 0.95, 1)},
    "duo": {"rows": 1, "columns": 2, "outline": "pill", "color": (0.98, 0.25, 0.19, 1)},
    "arcade": {"rows": 2, "columns": 2, "outline": "rounded", "color": (0.03, 0.65, 0.49, 1)},
    "cat": {"rows": 1, "columns": 1, "outline": "cat", "color": (0.65, 0.34, 0.93, 1)},
}
DEFAULTS = {
    "presets": list(PRESETS), "rows": None, "columns": None, "outline": None,
    "cutout_mm": 14.1, "plate_mm": 1.5, "relief_mm": 16.4,
    "height_mm": 12.5, "floor_mm": 1.8, "pitch_mm": 20.0, "body_span_mm": 30.0,
    "keyring": True, "ring_hole_mm": 4.5, "ring_wall_mm": 3.0,
    "preview_hardware": True, "coupons": True,
    "coupon_offsets_mm": [-0.2, -0.1, 0, 0.1, 0.2],
}
RANGES = {
    "cutout_mm": (13.7, 14.5), "plate_mm": (1.2, 1.8),
    "relief_mm": (16, 18), "height_mm": (11.5, 18), "floor_mm": (1.2, 3),
    "pitch_mm": (19, 24), "body_span_mm": (28, 40),
    "ring_hole_mm": (3, 6), "ring_wall_mm": (2, 4),
}


def finite_number(value):
    return type(value) in (int, float) and math.isfinite(value)


def validate_spec(overrides=None):
    if overrides is None:
        overrides = {}
    if not isinstance(overrides, dict):
        raise ValueError("Clicker specification must be a JSON object")
    unknown = set(overrides) - set(DEFAULTS)
    if unknown:
        raise ValueError(f"Unknown clicker controls: {sorted(unknown)}")
    spec = deepcopy({**DEFAULTS, **overrides})
    for name, (low, high) in RANGES.items():
        value = spec[name]
        if not finite_number(value) or not low <= value <= high:
            raise ValueError(f"{name} must be a finite number from {low} to {high} mm")
    for name in ("rows", "columns"):
        if spec[name] is not None and (type(spec[name]) is not int or not 1 <= spec[name] <= 3):
            raise ValueError(f"{name} must be an integer from 1 to 3, or null")
    if spec["outline"] not in (None, "rounded", "pill", "cat"):
        raise ValueError("outline must be rounded, pill, cat, or null")
    for name in ("keyring", "preview_hardware", "coupons"):
        if type(spec[name]) is not bool:
            raise ValueError(f"{name} must be a boolean")
    presets = spec["presets"]
    if (not isinstance(presets, list) or not presets
            or any(not isinstance(p, str) or p not in PRESETS for p in presets)
            or len(set(presets)) != len(presets)):
        raise ValueError("presets must be a nonempty unique list of known preset names")
    offsets = spec["coupon_offsets_mm"]
    if (not isinstance(offsets, list) or not 1 <= len(offsets) <= 7
            or any(not finite_number(v) or not -0.3 <= v <= 0.3 for v in offsets)
            or any(a >= b for a, b in zip(offsets, offsets[1:]))):
        raise ValueError("coupon_offsets_mm must contain 1–7 increasing finite offsets in -0.3..0.3")
    if spec["relief_mm"] - spec["cutout_mm"] < 0.8 - 1e-8:
        raise ValueError("relief_mm must exceed cutout_mm by at least 0.8 mm")
    if spec["pitch_mm"] - spec["relief_mm"] < 2 - 1e-8:
        raise ValueError("Adjacent relief cavities need at least 2 mm of material")
    if spec["height_mm"] - spec["floor_mm"] - spec["plate_mm"] < 8 - 1e-8:
        raise ValueError("Need at least 8 mm clear depth below the deck for provisional hardware")
    if spec["body_span_mm"] / 2 - spec["relief_mm"] / math.sqrt(2) < 2:
        raise ValueError("body_span_mm leaves less than 2 mm around square cavity corners")
    if spec["coupons"] and any(not 13.4-1e-8 <= spec["cutout_mm"] + v <= 14.8+1e-8 for v in offsets):
        raise ValueError("Coupon openings must stay in the prototype 13.4–14.8 mm range")
    return spec


def layout(spec, preset):
    base = PRESETS[preset]
    rows = spec["rows"] if spec["rows"] is not None else base["rows"]
    columns = spec["columns"] if spec["columns"] is not None else base["columns"]
    return {
        "rows": rows, "columns": columns,
        "outline": spec["outline"] or base["outline"],
        "width_mm": spec["body_span_mm"] + (columns - 1) * spec["pitch_mm"],
        "depth_mm": spec["body_span_mm"] + (rows - 1) * spec["pitch_mm"],
        "centres_mm": [
            [(x - (columns - 1) / 2) * spec["pitch_mm"],
             (y - (rows - 1) / 2) * spec["pitch_mm"]]
            for y in range(rows) for x in range(columns)
        ],
    }
