from pydantic import BaseModel, Field
from typing import Literal, Optional


PrinterType = Literal["FDM"]
MaterialType = Literal["PLA", "ABS", "PETG"]
PartIntent = Literal["functional", "cosmetic", "prototype", "snap_fit"]

class PrinterProfile(BaseModel):
    name: str
    type: PrinterType = "FDM"
    nozzle_diameter_mm: float = 0.4
    max_extruder_temp_c: float = 260.0
    max_bed_temp_c: float = 110.0
    build_volume_mm: tuple[float, float, float] = (200, 200, 200)
    bed_type: str = "PEI"

class MaterialProfile(BaseModel):
    name: MaterialType
    recommended_nozzle_temp_c: tuple[float, float]
    recommended_bed_temp_c: tuple[float, float]
    fan_speed_percent: tuple[int, int]
    warping_tendency: Literal["low", "medium", "high"]
    min_wall_thickness_mm: float = 0.8

class PartSpec(BaseModel):
    length_mm: float
    width_mm: float
    height_mm: float
    material: MaterialType
    intent: PartIntent = "functional"

class OptimizeRequest(BaseModel):
    part: PartSpec
    printer: PrinterProfile
    material: MaterialProfile
    layer_height_mm: Optional[float] = None

class SlicerSettings(BaseModel):
    layer_height_mm: float
    perimeters: int
    top_layers: int
    bottom_layers: int
    infill_pattern: Literal["grid", "gyroid", "lines", "cubic", "lightning"]
    infill_percent: int
    nozzle_temp_c: float
    bed_temp_c: float
    fan_speed_percent: int
    print_speed_mm_s: float
    support_enabled: bool
    support_type: Literal["normal", "tree", "none"]
    adhesion: Literal["skirt", "brim", "raft", "none"]

class OptimizationResult(BaseModel):
    slicer_settings: SlicerSettings
    risk_score: float = Field(ge=0, le=1)
    warnings: list[str] = []
    suggestions: list[str] = []
