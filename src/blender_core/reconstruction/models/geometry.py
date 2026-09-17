from typing import List, Optional, Literal, Dict
from pydantic import BaseModel, Field

class MaterialVoidNode(BaseModel):
    node_id: str
    node_type: Literal["solid", "cavity", "through_hole", "blind_hole"]
    parent_id: Optional[str] = None
    description: str = ""

class SectionStation(BaseModel):
    station_id: str
    z_height: float
    width: float # X dimension
    length: float # Y dimension
    corner_radius: float = 0.0 # Corner rounding
    shape: Literal["rectangle", "rounded_rectangle", "ellipse"] = "rounded_rectangle"

class SectionalScaffold(BaseModel):
    stations: List[SectionStation] = Field(default_factory=list)

class Parameter(BaseModel):
    param_id: str
    value: float
    unit: str = "mm"
    bounds: Optional[tuple[float, float]] = None
    classification: Literal["measured", "inferred", "assumed", "derived"] = "measured"
    is_editable: bool = True
    evidence_ref: Optional[str] = None

class FeatureNode(BaseModel):
    feature_id: str
    feature_type: Literal["envelope", "cavity", "fillet", "chamfer", "draft", "opening"]
    dependencies: List[str] = Field(default_factory=list)
    parameters: Dict[str, str] = Field(default_factory=dict) # param_name -> param_id

class ThicknessPolicy(BaseModel):
    region_id: str # e.g. "wall", "floor"
    nominal_thickness: float
    min_thickness: float
    max_thickness: float
    is_uniform: bool = True

class EdgeTreatment(BaseModel):
    treatment_type: Literal["fillet", "chamfer"]
    radius_or_distance: float = Field(gt=0.0)
    target_selector: Literal[
        "outer_vertical_corners",
        "inner_vertical_corners",
        "top_outer_rim",
        "top_inner_rim",
        "bottom_outer_base"
    ]

class GeometrySpec(BaseModel):
    envelope_type: Literal["extrude", "loft", "asymmetric_calibrator"] = "extrude"
    opening_required: bool = True
    closed_top: bool = False # For testing closed-top failure
    overall_width: float = 80.0
    overall_length: float = 60.0
    overall_height: float = 40.0
    wall_thickness: float = 2.5
    floor_thickness: float = 3.0
    draft_angle_deg: Optional[float] = None
    topology: List[MaterialVoidNode] = Field(default_factory=list)
    scaffold: SectionalScaffold = Field(default_factory=SectionalScaffold)
    parameters: Dict[str, Parameter] = Field(default_factory=dict)
    feature_graph: List[FeatureNode] = Field(default_factory=list)
    thickness_policies: List[ThicknessPolicy] = Field(default_factory=list)
    edge_treatments: List[EdgeTreatment] = Field(default_factory=list)
    unsupported_features: List[str] = Field(default_factory=list)
