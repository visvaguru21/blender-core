from typing import List, Optional, Tuple, Literal
from pydantic import BaseModel, Field

class PanelIdentity(BaseModel):
    panel_id: str
    source_image: str
    projection_type: Literal["orthographic", "perspective", "unknown"]
    confidence: float = Field(ge=0.0, le=1.0)
    view_label: Literal["front", "back", "left", "right", "top", "bottom", "isometric", "unknown"]
    crop_transform: Optional[Tuple[float, float, float, float]] = None # x, y, width, height

class CoordinateConvention(BaseModel):
    units: Literal["mm", "cm", "m", "in"] = "mm"
    up_axis: Literal["Z", "Y"] = "Z"
    front_axis: Literal["X", "-X", "Y", "-Y", "Z", "-Z"] = "-Y"

class DimensionObservation(BaseModel):
    entity_id: str
    panel_id: str
    measured_value: float
    tolerance: Optional[float] = None
    is_authoritative: bool = False
    confidence: float = Field(ge=0.0, le=1.0)
    provenance: str # E.g., "OCR from callout", "Pixel distance calibration"

class MaskReference(BaseModel):
    panel_id: str
    mask_type: Literal["silhouette", "landmark", "annotation_exclusion"]
    mask_path: str

class Conflict(BaseModel):
    conflict_id: str
    description: str
    involved_entities: List[str]
    resolution_policy: Optional[str] = None

class ProportionalRatio(BaseModel):
    ratio_id: str # e.g. "width_to_height", "length_to_height"
    primary_axis: Literal["width", "length", "height"]
    reference_axis: Literal["width", "length", "height"]
    ratio_value: float
    confidence: float = Field(ge=0.0, le=1.0)

class EvidenceLedger(BaseModel):
    coordinate_convention: CoordinateConvention = Field(default_factory=CoordinateConvention)
    panels: List[PanelIdentity] = Field(default_factory=list)
    dimensions: List[DimensionObservation] = Field(default_factory=list)
    masks: List[MaskReference] = Field(default_factory=list)
    conflicts: List[Conflict] = Field(default_factory=list)
    proportional_ratios: List[ProportionalRatio] = Field(default_factory=list)
    is_orthographic: bool = True
    perspective_distortion_score: float = Field(default=0.0, ge=0.0, le=1.0)
    is_scale_invariant: bool = False
