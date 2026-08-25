from .models import (
    OptimizeRequest,
    SlicerSettings,
    OptimizationResult,
    PartIntent,
    MaterialType,
)

def compute_slicer_settings(req: OptimizeRequest) -> SlicerSettings:
    """Rule-based slicer settings based on material, printer, and part intent."""
    part = req.part
    material = req.material
    printer = req.printer

    if req.layer_height_mm is not None:
        layer_height = req.layer_height_mm
    else:
        if part.intent == "cosmetic":
            layer_height = 0.12
        elif part.intent == "functional":
            layer_height = 0.2
        else:
            layer_height = 0.16

    if part.intent == "functional":
        perimeters = 4
        top_layers = 6
        bottom_layers = 6
    elif part.intent == "snap_fit":
        perimeters = 5
        top_layers = 4
        bottom_layers = 4
    elif part.intent == "cosmetic":
        perimeters = 3
        top_layers = 6
        bottom_layers = 4
    else:
        perimeters = 3
        top_layers = 4
        bottom_layers = 4

    if part.intent == "functional":
        infill_pattern = "gyroid"
        infill_percent = 40
    elif part.intent == "snap_fit":
        infill_pattern = "grid"
        infill_percent = 30
    elif part.intent == "cosmetic":
        infill_pattern = "lightning"
        infill_percent = 15
    else:
        infill_pattern = "grid"
        infill_percent = 20

    nozzle_temp = sum(material.recommended_nozzle_temp_c) / 2
    bed_temp = sum(material.recommended_bed_temp_c) / 2

    fan_min, fan_max = material.fan_speed_percent
    if part.intent == "functional":
        fan_speed = int((fan_min + fan_max) / 2)
    elif part.intent == "cosmetic":
        fan_speed = fan_max
    else:
        fan_speed = int((fan_min + fan_max) / 2)

    if part.intent == "cosmetic":
        print_speed = 40.0
    elif part.intent == "functional":
        print_speed = 50.0
    else:
        print_speed = 60.0

    support_enabled = part.height_mm > 30 and (part.length_mm < 20 or part.width_mm < 20)
    if support_enabled:
        support_type = "tree" if part.intent != "functional" else "normal"
    else:
        support_type = "none"

    warping = material.warping_tendency
    footprint = min(part.length_mm, part.width_mm)
    if warping == "high" or footprint < 30:
        adhesion = "brim"
    elif warping == "medium":
        adhesion = "skirt"
    else:
        adhesion = "skirt"

    return SlicerSettings(
        layer_height_mm=layer_height,
        perimeters=perimeters,
        top_layers=top_layers,
        bottom_layers=bottom_layers,
        infill_pattern=infill_pattern,
        infill_percent=infill_percent,
        nozzle_temp_c=nozzle_temp,
        bed_temp_c=bed_temp,
        fan_speed_percent=fan_speed,
        print_speed_mm_s=print_speed,
        support_enabled=support_enabled,
        support_type=support_type,
        adhesion=adhesion,
    )

def compute_risk_and_suggestions(req: OptimizeRequest, settings: SlicerSettings) -> OptimizationResult:
    """Compute a simple risk score and human-readable suggestions."""
    part = req.part
    material = req.material
    printer = req.printer

    warnings = []
    suggestions = []
    risk = 0.0

    if material.warping_tendency == "high":
        risk += 0.3
        suggestions.append("Use brim or raft; consider enclosure to reduce warping.")
    elif material.warping_tendency == "medium":
        risk += 0.15

    aspect_ratio = max(part.length_mm, part.width_mm) / max(part.height_mm, 1)
    if aspect_ratio > 4:
        risk += 0.2
        suggestions.append("Part is very flat; ensure good bed adhesion and consider slower first layer.")

    if part.height_mm > 100:
        risk += 0.15
        suggestions.append("Tall part: consider slower speeds and check Z-axis stability.")

    if part.intent == "functional":
        if settings.perimeters < 4:
            suggestions.append("For functional parts, consider increasing perimeters to 4+ for strength.")
        if settings.infill_percent < 30:
            suggestions.append("For load-bearing parts, consider infill ≥30% with gyroid or cubic pattern.")

    if part.intent == "snap_fit":
        suggestions.append("Ensure snap features are aligned with layer lines for better fatigue resistance.")

    if part.intent == "cosmetic":
        suggestions.append("Use conservative speeds and higher fan for better surface finish.")

    max_x, max_y, max_z = printer.build_volume_mm
    if part.length_mm > max_x or part.width_mm > max_y or part.height_mm > max_z:
        warnings.append("Part exceeds printer build volume; scale or reorient before printing.")
        risk += 0.4

    risk = min(risk, 1.0)

    return OptimizationResult(
        slicer_settings=settings,
        risk_score=risk,
        warnings=warnings,
        suggestions=suggestions,
    )

def optimize_print(req: OptimizeRequest) -> OptimizationResult:
    """Main entry point: compute settings + risk/suggestions."""
    settings = compute_slicer_settings(req)
    return compute_risk_and_suggestions(req, settings)
