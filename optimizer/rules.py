import math
from typing import List, Tuple
from .models import (
    OptimizeRequest,
    SlicerSettings,
    OptimizationResult,
    SettingOverride,
    PartIntent,
    MaterialType,
)


def compute_slicer_settings_and_overrides(req: OptimizeRequest) -> Tuple[SlicerSettings, List[SettingOverride]]:
    """Compute detailed slicer settings with explainable overrides and maker rationale."""
    part = req.part
    material = req.material
    printer = req.printer
    cal = req.calibration
    overrides: List[SettingOverride] = []

    # 1. Base Layer Height
    default_layer_height = 0.20
    if req.layer_height_mm is not None:
        layer_height = req.layer_height_mm
        if abs(layer_height - default_layer_height) > 1e-4:
            overrides.append(SettingOverride(
                setting="layer_height_mm",
                from_val=default_layer_height,
                to_val=layer_height,
                reason="User explicitly requested layer height override.",
                tradeoff="Alters vertical surface resolution and total layer count."
            ))
    else:
        if part.quality == "fine" or part.intent == "cosmetic":
            layer_height = 0.12
            overrides.append(SettingOverride(
                setting="layer_height_mm",
                from_val=0.20,
                to_val=0.12,
                reason="Cosmetic/fine quality intent requires thinner layer slices to eliminate visible stair-stepping.",
                tradeoff="Increases print duration by ~60% due to higher layer count."
            ))
        elif part.quality == "draft" or part.intent == "prototype":
            layer_height = 0.28
            overrides.append(SettingOverride(
                setting="layer_height_mm",
                from_val=0.20,
                to_val=0.28,
                reason="Prototype/draft intent maximizes volumetric throughput for rapid iteration.",
                tradeoff="Prominent visible layer lines and reduced fine vertical detail."
            ))
        elif part.intent == "functional":
            layer_height = 0.20
        else:
            layer_height = 0.16

    # 2. Perimeters (Wall Loops) & Shells
    default_perimeters = 3
    if part.intent == "functional":
        perimeters = 5 if part.safety == "conservative" else 4
        top_layers = 6
        bottom_layers = 5
        overrides.append(SettingOverride(
            setting="perimeters",
            from_val=default_perimeters,
            to_val=perimeters,
            reason="Functional load-bearing parts gain more torsional and flexural rigidity from wall loops than infill.",
            tradeoff="Slightly higher material consumption and increased print time on outer perimeters."
        ))
    elif part.intent == "snap_fit":
        perimeters = 5
        top_layers = 4
        bottom_layers = 4
        overrides.append(SettingOverride(
            setting="perimeters",
            from_val=default_perimeters,
            to_val=perimeters,
            reason="Snap-fit cantilevers require solid perimeter wall stacks to prevent inter-layer shear delamination.",
            tradeoff="Higher filament usage and stiffer flexural resistance."
        ))
    elif part.intent == "cosmetic":
        perimeters = 3
        top_layers = 6
        bottom_layers = 4
        overrides.append(SettingOverride(
            setting="top_layers",
            from_val=4,
            to_val=6,
            reason="Additional top solid layers prevent pillowed top surfaces when low infill is used.",
            tradeoff="Slightly increases top-surface print time."
        ))
    else:  # prototype
        perimeters = 2
        top_layers = 3
        bottom_layers = 3
        overrides.append(SettingOverride(
            setting="perimeters",
            from_val=default_perimeters,
            to_val=2,
            reason="Prototype parts minimize shell counts to speed up prototyping turnaround.",
            tradeoff="Lower mechanical durability and puncture resistance."
        ))

    # 3. Infill Pattern & Density
    default_infill = 15
    if part.intent == "functional":
        infill_pattern = "gyroid"
        infill_percent = 40 if part.safety == "conservative" else 30
        overrides.append(SettingOverride(
            setting="infill_pattern",
            from_val="grid",
            to_val="gyroid",
            reason="Gyroid infill distributes stress isotropically across X, Y, and Z directions without crossing nozzle paths.",
            tradeoff="Requires constant multi-axis acceleration and slightly higher slicer calculation time."
        ))
    elif part.intent == "snap_fit":
        infill_pattern = "grid"
        infill_percent = 25
    elif part.intent == "cosmetic":
        infill_pattern = "lightning"
        infill_percent = 15
        overrides.append(SettingOverride(
            setting="infill_pattern",
            from_val="grid",
            to_val="lightning",
            reason="Lightning infill anchors only to support top ceilings, saving interior mass for decorative models.",
            tradeoff="Part has almost zero internal structural crush resistance."
        ))
    else:
        infill_pattern = "grid"
        infill_percent = 15

    # 4. Thermal & Cooling Settings
    nozzle_temp = sum(material.recommended_nozzle_temp_c) / 2.0
    bed_temp = sum(material.recommended_bed_temp_c) / 2.0
    first_layer_nozzle = nozzle_temp + 5.0
    first_layer_bed = bed_temp + 5.0

    fan_min, fan_max = material.fan_speed_percent
    if material.name == "ABS" or material.name == "PC":
        fan_speed = fan_min  # Keep cooling minimal to prevent delamination
        overrides.append(SettingOverride(
            setting="fan_speed_percent",
            from_val=100,
            to_val=fan_speed,
            reason=f"{material.name} is highly susceptible to thermal contraction stress and requires minimal cooling.",
            tradeoff="Overhangs and bridges must rely on brief bridge fan bursts."
        ))
    elif part.intent == "cosmetic" or material.name == "PLA":
        fan_speed = fan_max
    else:
        fan_speed = int((fan_min + fan_max) / 2.0)

    # 5. Speeds & Dynamics
    base_max_speed = printer.max_print_speed_mm_s
    if part.intent == "cosmetic" or part.quality == "fine":
        print_speed = min(50.0, base_max_speed * 0.4)
        outer_wall_speed = min(30.0, print_speed * 0.6)
        inner_wall_speed = min(45.0, print_speed * 0.9)
    elif part.intent == "functional":
        print_speed = min(120.0, base_max_speed * 0.7)
        outer_wall_speed = min(60.0, print_speed * 0.6)
        inner_wall_speed = min(100.0, print_speed * 0.9)
    else:
        print_speed = min(200.0, base_max_speed)
        outer_wall_speed = min(100.0, print_speed * 0.6)
        inner_wall_speed = min(150.0, print_speed * 0.9)

    # 6. Support & Bed Adhesion
    support_enabled = part.height_mm > 30 and (part.length_mm < 20 or part.width_mm < 20)
    if support_enabled:
        support_type = "tree" if part.intent != "functional" else "normal"
    else:
        support_type = "none"

    warping = material.warping_tendency
    footprint = min(part.length_mm, part.width_mm)
    if warping == "high" or footprint < 25.0:
        adhesion = "brim"
        brim_width = 8.0 if warping == "high" else 5.0
        overrides.append(SettingOverride(
            setting="adhesion",
            from_val="skirt",
            to_val="brim",
            reason=f"High warping tendency ({material.name}) or narrow contact footprint ({footprint:.1f}mm) requires brim anchoring.",
            tradeoff="Requires post-processing brim trimming on edge surfaces."
        ))
    elif warping == "medium":
        adhesion = "skirt"
        brim_width = 0.0
    else:
        adhesion = "skirt"
        brim_width = 0.0

    # 7. Calibration Overrides
    retraction_dist = 0.8
    retraction_speed = 40.0
    if cal is not None:
        if cal.retraction_distance_mm is not None:
            retraction_dist = cal.retraction_distance_mm
        if cal.retraction_speed_mm_s is not None:
            retraction_speed = cal.retraction_speed_mm_s

    # Assemble SlicerSettings
    settings = SlicerSettings(
        layer_height_mm=round(layer_height, 3),
        first_layer_height_mm=0.2,
        line_width_mm=round(printer.nozzle_diameter_mm * 1.05, 2),
        perimeters=perimeters,
        top_layers=top_layers,
        bottom_layers=bottom_layers,
        infill_pattern=infill_pattern,
        infill_percent=infill_percent,
        nozzle_temp_c=round(nozzle_temp, 1),
        first_layer_nozzle_temp_c=round(first_layer_nozzle, 1),
        bed_temp_c=round(bed_temp, 1),
        first_layer_bed_temp_c=round(first_layer_bed, 1),
        fan_speed_percent=fan_speed,
        bridge_fan_speed_percent=100 if material.name != "ABS" else 40,
        print_speed_mm_s=round(print_speed, 1),
        outer_wall_speed_mm_s=round(outer_wall_speed, 1),
        inner_wall_speed_mm_s=round(inner_wall_speed, 1),
        travel_speed_mm_s=min(250.0, printer.max_print_speed_mm_s * 1.2),
        bridge_speed_mm_s=30.0,
        support_enabled=support_enabled,
        support_type=support_type,
        support_density_percent=20,
        support_z_distance_mm=round(layer_height, 2),
        support_interface_layers=3,
        adhesion=adhesion,
        brim_width_mm=brim_width,
        skirt_loops=2,
        retraction_distance_mm=round(retraction_dist, 2),
        retraction_speed_mm_s=round(retraction_speed, 1),
        z_hop_mm=0.2,
        ironing=True if part.intent == "cosmetic" else False,
        seam_position="rear" if part.intent == "cosmetic" else "aligned"
    )

    return settings, overrides


def compute_risk_and_suggestions(
    req: OptimizeRequest,
    settings: SlicerSettings,
    overrides: List[SettingOverride]
) -> OptimizationResult:
    """Compute an objective print risk score (0-1), warnings, suggestions, and mass/time estimates."""
    part = req.part
    material = req.material
    printer = req.printer

    warnings: List[str] = []
    suggestions: List[str] = []
    risk = 0.0

    # Material Warping Risk
    if material.warping_tendency == "high":
        risk += 0.30
        if not printer.enclosure:
            warnings.append(
                f"{material.name} printed without an enclosed chamber has a high risk of corner lifting and layer cracking."
            )
            risk += 0.15
        suggestions.append(f"Use {settings.adhesion} and preheat the heated bed to {settings.bed_temp_c}°C for 10 min.")
    elif material.warping_tendency == "medium":
        risk += 0.10

    # Aspect Ratio & Geometry Risk
    footprint = min(part.length_mm, part.width_mm)
    max_lateral = max(part.length_mm, part.width_mm)
    aspect_ratio = max_lateral / max(part.height_mm, 1.0)

    if aspect_ratio > 5.0 and part.height_mm < 4.0:
        risk += 0.20
        suggestions.append("Very thin/wide flat part: ensure perfectly leveled bed to avoid edge curl.")

    if part.height_mm > 120.0 and footprint < 30.0:
        risk += 0.25
        warnings.append(
            f"Tall aspect ratio ({part.height_mm}mm height with {footprint}mm base): high risk of print wobble or bed detachment."
        )
        suggestions.append("Add a wide brim (8mm+) or orient horizontally to lower the center of gravity.")

    # Build Volume Bounds Check
    max_x, max_y, max_z = printer.build_volume_mm
    if part.length_mm > max_x or part.width_mm > max_y or part.height_mm > max_z:
        warnings.append(
            f"Part dimensions ({part.length_mm}x{part.width_mm}x{part.height_mm}mm) exceed printer build volume "
            f"({max_x}x{max_y}x{max_z}mm)."
        )
        risk += 0.50

    # Intent-Specific Suggestions
    if part.intent == "functional":
        suggestions.append("Mechanical strength maximized via Gyroid infill and reinforced perimeter walls.")
    elif part.intent == "snap_fit":
        suggestions.append("Align snap-fit arm flexure along XY build plane so layer boundaries are in compression, not tension.")
    elif part.intent == "cosmetic":
        suggestions.append("Top-surface ironing enabled; seams aligned to rear for a clean cosmetic facade.")

    # Estimated Mass & Print Time Heuristics
    part_volume_cm3 = (part.length_mm * part.width_mm * part.height_mm) / 1000.0
    effective_density_factor = 0.25 + (settings.infill_percent / 100.0) * 0.40
    estimated_mass_g = round(part_volume_cm3 * material.density_g_cm3 * effective_density_factor, 1)

    layer_count = int(math.ceil(part.height_mm / max(settings.layer_height_mm, 0.05)))
    est_seconds_per_layer = max(10, int((part.length_mm + part.width_mm) / max(settings.print_speed_mm_s, 10) * 8))
    estimated_time_s = int(layer_count * est_seconds_per_layer)

    risk = min(max(round(risk, 2), 0.0), 1.0)

    return OptimizationResult(
        slicer_settings=settings,
        risk_score=risk,
        warnings=warnings,
        suggestions=suggestions,
        overrides=overrides,
        estimated_print_time_s=estimated_time_s,
        estimated_filament_g=estimated_mass_g
    )


def optimize_print(req: OptimizeRequest) -> OptimizationResult:
    """Main entry point for calculating optimized print settings, explainability overrides, and risk."""
    settings, overrides = compute_slicer_settings_and_overrides(req)
    return compute_risk_and_suggestions(req, settings, overrides)
