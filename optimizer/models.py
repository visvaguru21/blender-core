import math
from typing import Literal, Optional, List, Dict, Any, Union
from pydantic import BaseModel, Field, field_validator, model_validator


PrinterType = Literal["FDM"]
MaterialType = Literal["PLA", "ABS", "PETG", "TPU", "PC", "PA-CF"]
PartIntent = Literal["functional", "cosmetic", "prototype", "snap_fit"]
QualityPreset = Literal["draft", "standard", "fine", "ultra_fine"]
SafetyProfile = Literal["conservative", "balanced", "aggressive"]


class PrinterProfile(BaseModel):
    name: str
    type: PrinterType = "FDM"
    nozzle_diameter_mm: float = Field(default=0.4, gt=0.05, le=1.4)
    max_extruder_temp_c: float = Field(default=260.0, gt=100.0, le=500.0)
    max_bed_temp_c: float = Field(default=110.0, ge=0.0, le=200.0)
    build_volume_mm: tuple[float, float, float] = Field(default=(200.0, 200.0, 200.0))
    bed_type: str = "PEI"
    enclosure: bool = False
    max_print_speed_mm_s: float = 300.0
    max_accel_mm_s2: float = 10000.0


class MaterialProfile(BaseModel):
    name: MaterialType
    recommended_nozzle_temp_c: tuple[float, float]
    recommended_bed_temp_c: tuple[float, float]
    fan_speed_percent: tuple[int, int]
    warping_tendency: Literal["low", "medium", "high"]
    min_wall_thickness_mm: float = 0.8
    density_g_cm3: float = 1.24
    cost_per_kg_usd: float = 20.0


class CalibrationData(BaseModel):
    flow_multiplier: float = Field(default=1.0, ge=0.7, le=1.3)
    pressure_advance: float = Field(default=0.02, ge=0.0, le=0.5)
    max_volumetric_speed_mm3_s: float = Field(default=15.0, gt=1.0, le=40.0)
    retraction_distance_mm: Optional[float] = Field(default=None, ge=0.0, le=10.0)
    retraction_speed_mm_s: Optional[float] = Field(default=None, ge=5.0, le=150.0)
    z_offset_mm: float = 0.0


class PartSpec(BaseModel):
    length_mm: float = Field(..., gt=0.0, le=2000.0, description="Part length in mm")
    width_mm: float = Field(..., gt=0.0, le=2000.0, description="Part width in mm")
    height_mm: float = Field(..., gt=0.0, le=2000.0, description="Part height in mm")
    material: MaterialType = "PLA"
    intent: PartIntent = "functional"
    quality: QualityPreset = "standard"
    safety: SafetyProfile = "balanced"

    @field_validator("length_mm", "width_mm", "height_mm")
    @classmethod
    def validate_finite_positive(cls, v: float, info) -> float:
        if not math.isfinite(v) or v <= 0:
            raise ValueError(f"{info.field_name} must be a finite positive number greater than zero")
        if v > 2000.0:
            raise ValueError(f"{info.field_name} exceeds maximum allowable dimension of 2000 mm")
        return round(float(v), 3)


class OptimizeRequest(BaseModel):
    part: PartSpec
    printer: PrinterProfile
    material: MaterialProfile
    layer_height_mm: Optional[float] = None
    calibration: Optional[CalibrationData] = None

    @model_validator(mode="after")
    def validate_cross_constraints(self) -> "OptimizeRequest":
        # Validate layer height vs nozzle diameter
        nozzle = self.printer.nozzle_diameter_mm
        min_lh = round(nozzle * 0.2, 3)
        max_lh = round(nozzle * 0.75, 3)

        if self.layer_height_mm is not None:
            if not math.isfinite(self.layer_height_mm) or self.layer_height_mm <= 0:
                raise ValueError("layer_height_mm must be a positive finite number")
            if self.layer_height_mm < 0.05 or self.layer_height_mm > max_lh:
                raise ValueError(
                    f"Requested layer height {self.layer_height_mm}mm is invalid for nozzle diameter "
                    f"{nozzle}mm (expected range: {min_lh}mm - {max_lh}mm)"
                )

        # Validate material temp requirements against printer capability
        min_mat_nozzle, max_mat_nozzle = self.material.recommended_nozzle_temp_c
        if min_mat_nozzle > self.printer.max_extruder_temp_c:
            raise ValueError(
                f"Material {self.material.name} requires nozzle temp ≥ {min_mat_nozzle}°C, but "
                f"printer {self.printer.name} max extruder temp is {self.printer.max_extruder_temp_c}°C"
            )

        min_mat_bed, max_mat_bed = self.material.recommended_bed_temp_c
        if min_mat_bed > self.printer.max_bed_temp_c:
            raise ValueError(
                f"Material {self.material.name} requires bed temp ≥ {min_mat_bed}°C, but "
                f"printer {self.printer.name} max bed temp is {self.printer.max_bed_temp_c}°C"
            )

        return self


class SettingOverride(BaseModel):
    setting: str
    from_val: Any
    to_val: Any
    reason: str
    tradeoff: str


class SlicerSettings(BaseModel):
    layer_height_mm: float
    first_layer_height_mm: float = 0.2
    line_width_mm: float = 0.42
    perimeters: int
    top_layers: int
    bottom_layers: int
    infill_pattern: Literal["grid", "gyroid", "lines", "cubic", "lightning", "honeycomb"]
    infill_percent: int
    nozzle_temp_c: float
    first_layer_nozzle_temp_c: float
    bed_temp_c: float
    first_layer_bed_temp_c: float
    fan_speed_percent: int
    bridge_fan_speed_percent: int = 100
    print_speed_mm_s: float
    outer_wall_speed_mm_s: float
    inner_wall_speed_mm_s: float
    travel_speed_mm_s: float = 200.0
    bridge_speed_mm_s: float = 30.0
    support_enabled: bool
    support_type: Literal["normal", "tree", "none"]
    support_density_percent: int = 20
    support_z_distance_mm: float = 0.2
    support_interface_layers: int = 3
    adhesion: Literal["skirt", "brim", "raft", "none"]
    brim_width_mm: float = 5.0
    skirt_loops: int = 2
    retraction_distance_mm: float = 0.8
    retraction_speed_mm_s: float = 40.0
    z_hop_mm: float = 0.2
    ironing: bool = False
    seam_position: Literal["aligned", "rear", "random", "nearest"] = "aligned"


class OptimizationResult(BaseModel):
    slicer_settings: SlicerSettings
    risk_score: float = Field(ge=0.0, le=1.0)
    warnings: list[str] = []
    suggestions: list[str] = []
    overrides: list[SettingOverride] = []
    estimated_print_time_s: Optional[int] = None
    estimated_filament_g: Optional[float] = None


class MeshHealthReport(BaseModel):
    job_id: str
    filename: str
    is_watertight: bool
    is_winding_consistent: bool
    components: int
    vertices_count: int
    faces_count: int
    bounds_mm: tuple[float, float, float]
    volume_mm3: float
    surface_area_mm2: float
    min_thickness_est_mm: Optional[float] = None
    small_holes_count: int = 0
    issues: list[str] = []
    repair_actions: list[str] = []
    overhang_pct: float = 0.0
    overhang_area_mm2: float = 0.0
    support_needed: bool = False
    build_volume_fit: bool = True


class OrientationCandidate(BaseModel):
    label: str
    euler_degrees: list[float]
    rotation_matrix: list[list[float]]
    composite_score: float
    strength_score: float
    support_score: float
    height_score: float
    z_height_mm: float
    overhang_area_mm2: float
    overhang_pct: float
    support_needed: bool
    rationale: str


class OrientationRecommendation(BaseModel):
    best_orientation: OrientationCandidate
    is_reorientation_recommended: bool
    support_area_reduction_percent: float = 0.0
    estimated_support_volume_reduction_percent: float = 0.0
    confidence: float = 0.9
    tradeoffs: list[str] = []
    ranked_candidates: list[OrientationCandidate] = []


class SliceRequest(BaseModel):
    job_id: str
    printer_profile: str = "generic_04_nozzle"
    material_profile: str = "PLA"
    rotation_euler_deg: Optional[list[float]] = None
    slicer_settings: Optional[Dict[str, Any]] = None


class SliceResult(BaseModel):
    status: Literal["SUCCESS", "FAILED", "SIMULATED"]
    job_id: str
    print_time_s: int
    print_time_str: str
    filament_used_g: float
    filament_used_m: float
    filament_cost_usd: float
    layer_count: int
    max_speed_mm_s: float
    warnings: list[str] = []
    feature_times_s: Dict[str, float] = {}
    gcode_url: Optional[str] = None


FailureType = Literal[
    "success",
    "first_layer_failure",
    "warping_lifting",
    "stringing",
    "under_extrusion",
    "over_extrusion",
    "layer_separation",
    "support_scarring",
    "dimensional_inaccuracy",
    "bridge_collapse",
    "other"
]


class JobFeedback(BaseModel):
    job_id: str
    outcome: Literal["success", "partial_success", "failed"]
    failure_type: FailureType = "success"
    user_notes: str = ""
    rating: int = Field(default=5, ge=1, le=5)
    timestamp: Optional[str] = None


class JobRecord(BaseModel):
    job_id: str
    created_at: str
    filename: Optional[str] = None
    printer: str
    material: str
    intent: str
    mesh_report: Optional[MeshHealthReport] = None
    orientation: Optional[OrientationRecommendation] = None
    optimization: Optional[OptimizationResult] = None
    slice_result: Optional[SliceResult] = None
    feedback: Optional[JobFeedback] = None
