"""Versioned Lithophane Studio preset catalog.

Every selectable photo preset resolves a complete specification. Gated entries
are visible for roadmap transparency but cannot be submitted as verified modes.
"""

from __future__ import annotations

import math
from typing import Any, Dict, List

from .spec import AspectMode, ButtressSpec, LithophaneSpec, MountType, ShapeType


def _spec(**overrides: Any) -> Dict[str, Any]:
    values: Dict[str, Any] = {
        "spec_version": 2,
        "algorithm_version": "lithophane-v2",
        "shape": ShapeType.FLAT,
        "width_mm": 100.0,
        "height_mm": 100.0,
        "radius_mm": 60.0,
        "arc_angle_deg": 90.0,
        "min_thickness_mm": 0.8,
        "max_thickness_mm": 3.0,
        "layer_height_mm": 0.08,
        "pitch_mm": 0.25,
        "filament_id": "generic_lithophane_pla_white",
        "optical_gamma": 2.0,
        "aspect_mode": AspectMode.PRESERVE,
        "enable_deconvolution": False,
        "psf_sigma_mm": 0.35,
        "rl_iterations": 8,
        "enable_dithering": False,
        "mount_type": MountType.FRAME_BORDER,
        "border_width_mm": 3.0,
        "frame_thickness_mm": 3.0,
        "buttress": ButtressSpec(enabled=False),
        "add_mouse_ears": False,
    }
    values.update(overrides)
    spec = LithophaneSpec(**values)
    spec.validate()
    return spec.to_dict()


def _photo(
    preset_id: str,
    name: str,
    width: float,
    height: float,
    *,
    shape: ShapeType = ShapeType.FLAT,
    angle: float = 90.0,
    lamp_adapter_id: str | None = None,
    description: str,
) -> Dict[str, Any]:
    total_arc = width + 6.0
    radius = total_arc / math.radians(angle) if shape == ShapeType.CURVED_ARC else 60.0
    spec = _spec(
        shape=shape,
        width_mm=width,
        height_mm=height,
        radius_mm=radius,
        lamp_adapter_id=lamp_adapter_id,
        arc_angle_deg=angle,
    )
    return {
        "id": preset_id,
        "version": 1,
        "name": name,
        "kind": "photo_panel",
        "availability": "available",
        "quality_status": "geometry_checks_required_per_job",
        "description": description,
        "spec": spec,
        **spec,
    }


PHOTO_PRESETS: List[Dict[str, Any]] = [
    _photo("portrait_mini_60x80", "Small portrait", 60, 80, description="Low-cost 3:4 detail trial."),
    _photo("portrait_classic_90x120", "Classic portrait", 90, 120, description="Balanced 3:4 portrait panel."),
    _photo("portrait_large_120x160", "Large portrait", 120, 160, description="Higher-detail 3:4 portrait."),
    _photo("landscape_classic_120x90", "Landscape photo", 120, 90, description="Standard 4:3 landscape or group photo."),
    _photo("landscape_wide_150x100", "Wide landscape", 150, 100, description="Wide 3:2 photograph."),
    _photo("square_100", "Square photo", 100, 100, description="Square composition."),
    _photo("panorama_180x60", "Panorama", 180, 60, description="Wide 3:1 panoramic composition."),
    _photo("arc_portrait_gentle_90x120", "Gentle curved portrait", 90, 120, shape=ShapeType.CURVED_ARC, angle=60, description="Shallow 60° portrait arc."),
    _photo("arc_portrait_classic_90x120", "Curved portrait", 90, 120, shape=ShapeType.CURVED_ARC, angle=90, description="Self-standing 90° portrait arc."),
    _photo("arc_portrait_deep_90x120", "Deep curved portrait", 90, 120, shape=ShapeType.CURVED_ARC, angle=120, description="Deep 120° portrait arc."),
    _photo("arc_landscape_120x90", "Curved landscape", 120, 90, shape=ShapeType.CURVED_ARC, angle=90, description="Desk-size 90° landscape arc."),
    _photo("arc_square_100", "Curved square", 100, 100, shape=ShapeType.CURVED_ARC, angle=90, description="Square 90° arc."),
    _photo("joyvision_arc_90x120", "Philips JoyVision lamp panel", 90, 120,
           shape=ShapeType.CURVED_ARC, angle=120,
           lamp_adapter_id="philips_joyvision_27_32_v1",
           description="120° panel fused to the fitted 27/32 mm lamp collar. Reprint the whole assembly for each photo."),
    _photo("joyvision_arc_120x80", "Philips JoyVision landscape lamp panel", 120, 80,
           shape=ShapeType.CURVED_ARC, angle=120,
           lamp_adapter_id="philips_joyvision_27_32_v1",
           description="120° landscape panel fused to the fitted 27/32 mm lamp collar. Proportioned for 3:2 landscape photos."),
]


CALIBRATION_PRESETS: List[Dict[str, Any]] = [
    {
        "id": "calibration_step_wedge", "version": 1, "name": "Transmission step wedge",
        "kind": "calibration", "availability": "separate_tool", "quality_status": "geometry_verified",
        "description": "Eight thickness steps for measured transmission calibration.",
    },
    {
        "id": "calibration_tone_ramp", "version": 1, "name": "Tone ramp",
        "kind": "calibration", "availability": "gated", "quality_status": "not_implemented",
        "description": "Monotonic gradient and endpoint patches.",
    },
    {
        "id": "calibration_detail_chart", "version": 1, "name": "Detail chart",
        "kind": "calibration", "availability": "gated", "quality_status": "not_implemented",
        "description": "Orientation, line-pair, edge, and tonal-detail fixture.",
    },
]


GATED_PRESETS: List[Dict[str, Any]] = [
    {"id": "cylinder_led_d80_h100", "version": 1, "name": "80 mm LED cylinder", "kind": "advanced", "availability": "gated", "quality_status": "seam_and_base_unverified", "description": "Requires periodic seam and LED-base verification."},
    {"id": "globe_led_d120", "version": 1, "name": "120 mm LED globe", "kind": "advanced", "availability": "gated", "quality_status": "projection_and_opening_unverified", "description": "Requires pole projection and base-opening verification."},
    {"id": "photo_stand_insert_custom", "version": 1, "name": "Measured stand insert", "kind": "advanced", "availability": "gated", "quality_status": "fit_measurements_required", "description": "Requires measured mating hardware and fit coupon."},
    {"id": "led_puck_panel_custom", "version": 1, "name": "Measured LED puck panel", "kind": "advanced", "availability": "gated", "quality_status": "fit_and_thermal_evidence_required", "description": "Requires exact puck, cable, retention, and lighting dimensions."},
    {"id": "cmyw_flat_color_experimental", "version": 1, "name": "CMYW color panel", "kind": "advanced", "availability": "gated", "quality_status": "multi_material_geometry_unverified", "description": "Requires non-overlapping bodies and verified slicer mapping."},
]


LEGACY_PRESETS: List[Dict[str, Any]] = [
    {"id": "flat_framed_100", "version": 0, "name": "Legacy flat framed 100", "kind": "legacy", "availability": "deprecated", "quality_status": "legacy_semantics", "description": "Read-only compatibility ID; use square_100.", "replacement_id": "square_100"},
    {"id": "curved_arc_120", "version": 0, "name": "Legacy curved arc 120°", "kind": "legacy", "availability": "deprecated", "quality_status": "legacy_width_semantics", "description": "Read-only compatibility ID; use arc_portrait_deep_90x120.", "replacement_id": "arc_portrait_deep_90x120"},
    {"id": "cylinder_tealight", "version": 0, "name": "Legacy tea-light cylinder", "kind": "legacy", "availability": "disabled", "quality_status": "open_flame_and_geometry_unsafe", "description": "Disabled; no open-flame use.", "replacement_id": "cylinder_led_d80_h100"},
    {"id": "instax_stand_rebate", "version": 0, "name": "Legacy photo stand rebate", "kind": "legacy", "availability": "disabled", "quality_status": "rebate_not_modeled", "description": "Disabled until measured rebate geometry exists.", "replacement_id": "photo_stand_insert_custom"},
]


def get_preset_catalog(*, include_legacy: bool = True) -> List[Dict[str, Any]]:
    catalog = [*PHOTO_PRESETS, *CALIBRATION_PRESETS, *GATED_PRESETS]
    if include_legacy:
        catalog.extend(LEGACY_PRESETS)
    return catalog


def get_selectable_preset(preset_id: str) -> Dict[str, Any]:
    for preset in PHOTO_PRESETS:
        if preset["id"] == preset_id:
            return preset
    raise ValueError(f"Preset '{preset_id}' is not available for photo generation")
