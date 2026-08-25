from .models import PrinterProfile, MaterialProfile

PRINTER_PROFILES = {
    "generic_04_nozzle": PrinterProfile(
        name="Generic 0.4mm nozzle FDM",
        nozzle_diameter_mm=0.4,
        max_extruder_temp_c=260.0,
        max_bed_temp_c=110.0,
        build_volume_mm=(200, 200, 200),
        bed_type="PEI",
    ),
    "prusa_mk4": PrinterProfile(
        name="Prusa MK4",
        nozzle_diameter_mm=0.4,
        max_extruder_temp_c=290.0,
        max_bed_temp_c=120.0,
        build_volume_mm=(250, 210, 220),
        bed_type="PEI",
    ),
}

MATERIAL_PROFILES = {
    "PLA": MaterialProfile(
        name="PLA",
        recommended_nozzle_temp_c=(190, 220),
        recommended_bed_temp_c=(50, 70),
        fan_speed_percent=(80, 100),
        warping_tendency="low",
        min_wall_thickness_mm=0.8,
    ),
    "ABS": MaterialProfile(
        name="ABS",
        recommended_nozzle_temp_c=(230, 260),
        recommended_bed_temp_c=(90, 110),
        fan_speed_percent=(0, 30),
        warping_tendency="high",
        min_wall_thickness_mm=1.0,
    ),
    "PETG": MaterialProfile(
        name="PETG",
        recommended_nozzle_temp_c=(220, 250),
        recommended_bed_temp_c=(70, 90),
        fan_speed_percent=(20, 50),
        warping_tendency="medium",
        min_wall_thickness_mm=0.8,
    ),
}
