from typing import List, Optional, Literal, Dict
from pydantic import BaseModel, Field

class RenderContract(BaseModel):
    resolution: tuple[int, int] = (1024, 1024)
    camera_type: Literal["orthographic", "perspective"] = "orthographic"
    camera_scale: float = 1.0

class ValidationConfig(BaseModel):
    check_thickness: bool = True
    check_draft: bool = False
    check_manifold: bool = True

class BuildReport(BaseModel):
    success: bool
    failed_features: List[str] = Field(default_factory=list)
    export_paths: Dict[str, str] = Field(default_factory=dict) # E.g. 'step': '/path/to.step'
    warnings: List[str] = Field(default_factory=list)

class ExecutionStatus(BaseModel):
    status: Literal[
        "in_progress",
        "accepted_against_supplied_constraints",
        "underdetermined",
        "inconsistent_evidence",
        "unsupported_geometry",
        "not_converged",
        "execution_failure"
    ] = "in_progress"
    iteration_count: int = 0
    max_iterations: int = 10
    build_reports: List[BuildReport] = Field(default_factory=list)
    environment_provenance: Dict[str, str] = Field(default_factory=dict)
