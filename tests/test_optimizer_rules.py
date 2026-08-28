import pytest
from pydantic import ValidationError

from optimizer.models import (
    PartSpec,
    OptimizeRequest,
    PrinterProfile,
    MaterialProfile,
    CalibrationData,
)
from optimizer.profiles import PRINTER_PROFILES, MATERIAL_PROFILES
from optimizer.rules import optimize_print, compute_slicer_settings_and_overrides


def test_functional_pla_defaults():
    """Verify standard functional PLA defaults: 4+ perimeters, gyroid infill, moderate fan."""
    part = PartSpec(length_mm=100.0, width_mm=50.0, height_mm=20.0, material="PLA", intent="functional")
    req = OptimizeRequest(
        part=part,
        printer=PRINTER_PROFILES["generic_04_nozzle"],
        material=MATERIAL_PROFILES["PLA"]
    )
    res = optimize_print(req)
    settings = res.slicer_settings

    assert settings.perimeters >= 4
    assert settings.infill_pattern == "gyroid"
    assert settings.infill_percent >= 30
    assert settings.layer_height_mm == 0.20
    assert settings.adhesion == "skirt"
    assert res.risk_score < 0.3


def test_cosmetic_pla_settings():
    """Verify cosmetic PLA uses fine layer height, lightning infill, max fan, and ironing."""
    part = PartSpec(length_mm=80.0, width_mm=80.0, height_mm=30.0, material="PLA", intent="cosmetic")
    req = OptimizeRequest(
        part=part,
        printer=PRINTER_PROFILES["generic_04_nozzle"],
        material=MATERIAL_PROFILES["PLA"]
    )
    res = optimize_print(req)
    settings = res.slicer_settings

    assert settings.layer_height_mm == 0.12
    assert settings.infill_pattern == "lightning"
    assert settings.infill_percent == 15
    assert settings.fan_speed_percent == 100
    assert settings.ironing is True
    assert settings.seam_position == "rear"
    # Ensure explainability overrides exist
    assert any(o.setting == "layer_height_mm" for o in res.overrides)
    assert any(o.setting == "infill_pattern" for o in res.overrides)


def test_abs_warping_and_brim_recommendation():
    """Verify ABS triggers high warping risk, brim adhesion, and minimal cooling."""
    part = PartSpec(length_mm=120.0, width_mm=60.0, height_mm=15.0, material="ABS", intent="functional")
    req = OptimizeRequest(
        part=part,
        printer=PRINTER_PROFILES["generic_04_nozzle"],
        material=MATERIAL_PROFILES["ABS"]
    )
    res = optimize_print(req)
    settings = res.slicer_settings

    assert settings.adhesion == "brim"
    assert settings.brim_width_mm >= 5.0
    assert settings.fan_speed_percent <= 25
    assert settings.bed_temp_c >= 95.0
    assert res.risk_score >= 0.30
    assert any("enclosure" in s.lower() or "brim" in s.lower() for s in res.suggestions)


def test_petg_cooling_and_temperatures():
    """Verify PETG temperature ranges and balanced fan cooling (25-50%)."""
    part = PartSpec(length_mm=50.0, width_mm=50.0, height_mm=50.0, material="PETG", intent="functional")
    req = OptimizeRequest(
        part=part,
        printer=PRINTER_PROFILES["generic_04_nozzle"],
        material=MATERIAL_PROFILES["PETG"]
    )
    res = optimize_print(req)
    settings = res.slicer_settings

    assert 225.0 <= settings.nozzle_temp_c <= 250.0
    assert 70.0 <= settings.bed_temp_c <= 85.0
    assert 25 <= settings.fan_speed_percent <= 50


def test_snap_fit_shell_recommendations():
    """Verify snap-fit parts get reinforced perimeters (5 perimeters) for inter-layer flex strength."""
    part = PartSpec(length_mm=60.0, width_mm=20.0, height_mm=10.0, material="PLA", intent="snap_fit")
    req = OptimizeRequest(
        part=part,
        printer=PRINTER_PROFILES["generic_04_nozzle"],
        material=MATERIAL_PROFILES["PLA"]
    )
    res = optimize_print(req)
    settings = res.slicer_settings

    assert settings.perimeters == 5
    assert any("snap" in s.lower() for s in res.suggestions)


def test_build_volume_failure_detection():
    """Verify warning and elevated risk score when part dimensions exceed printer build envelope."""
    # generic_04_nozzle volume is (200, 200, 200)
    part = PartSpec(length_mm=250.0, width_mm=100.0, height_mm=50.0, material="PLA", intent="functional")
    req = OptimizeRequest(
        part=part,
        printer=PRINTER_PROFILES["generic_04_nozzle"],
        material=MATERIAL_PROFILES["PLA"]
    )
    res = optimize_print(req)

    assert any("exceed" in w.lower() for w in res.warnings)
    assert res.risk_score >= 0.50


def test_input_dimension_validation():
    """Verify rejection of zero, negative, or non-finite dimensions."""
    with pytest.raises(ValidationError):
        PartSpec(length_mm=-10.0, width_mm=50.0, height_mm=20.0, material="PLA")

    with pytest.raises(ValidationError):
        PartSpec(length_mm=0.0, width_mm=50.0, height_mm=20.0, material="PLA")

    with pytest.raises(ValidationError):
        PartSpec(length_mm=float("nan"), width_mm=50.0, height_mm=20.0, material="PLA")


def test_layer_height_vs_nozzle_constraint():
    """Verify layer height must be within ~20% to 75% of nozzle diameter."""
    part = PartSpec(length_mm=50.0, width_mm=50.0, height_mm=20.0, material="PLA")
    
    # 0.4mm nozzle -> max allowed is ~0.30mm, 0.45mm should fail
    with pytest.raises(ValidationError):
        OptimizeRequest(
            part=part,
            printer=PRINTER_PROFILES["generic_04_nozzle"],
            material=MATERIAL_PROFILES["PLA"],
            layer_height_mm=0.45
        )


def test_temperature_printer_capability_check():
    """Verify error if material required temperatures exceed printer maximum capability."""
    part = PartSpec(length_mm=50.0, width_mm=50.0, height_mm=20.0, material="PC")
    
    # Custom low-temp printer
    low_temp_printer = PrinterProfile(
        name="Low Temp Toy Printer",
        max_extruder_temp_c=220.0,
        max_bed_temp_c=60.0
    )
    
    with pytest.raises(ValidationError):
        OptimizeRequest(
            part=part,
            printer=low_temp_printer,
            material=MATERIAL_PROFILES["PC"]
        )
