"""
Texture / pattern transfer as a constrained reconstruction pipeline.

This subpackage applies the same interpretation -> construction -> validation
discipline as the geometry reconstruction workflow, but to texture / pattern
transfer. Instead of "copy this material onto my model", it:

  1. inspects and classifies the reference material   (reference_inspector, T1)
  2. builds a validated pattern specification          (pattern_spec, T2)
  3. extracts / reconstructs a reusable pattern        (pattern_extractor, T3)
  4. generates a controlled per-region target mapping  (surface_mapping, T4)
  5. applies appearance or geometric relief            (pattern_applicator, T5)
  6. validates and applies bounded correction          (pattern_validator +
                                                         pattern_fitter, T6)
  7. runs the transactional pipeline with rollback     (pattern_orchestrator, T7)

The modules operate on abstract, serialisable scene/material descriptions so the
logic is fully testable without a live Blender; a thin ``bpy`` adapter plugs in
at the same boundaries. New modules are new boundaries and do not modify the
existing geometry workflow.
"""

from .pattern_spec import (
    PatternSpec,
    PhysicalScale,
    Orientation,
    SurfaceScope,
    MappingConfig,
    ReliefConfig,
    QualityLimits,
)
from .reference_inspector import (
    inspect_reference,
    ReferenceInspection,
    UnresolvedDependencyError,
)
from .pattern_extractor import extract_pattern, ExtractedPattern, ExtractionError
from .surface_mapping import (
    SurfaceRegion,
    MappingPlan,
    plan_mapping,
    MappingError,
    measure_distortion_pct,
)
from .pattern_applicator import (
    apply_pattern,
    apply_appearance,
    apply_relief,
    AppliedState,
    ApplicationError,
)
from .pattern_validator import validate_result, MeasuredValues, ValidationReport
from .pattern_fitter import BoundedPatternFitter, CorrectionBounds, FitOutcome
from .pattern_orchestrator import (
    PatternTransferOrchestrator,
    TransferResult,
    OUTCOME_STATES,
    ACCEPTED,
    MISSING_SOURCE_ASSETS,
    UNSUPPORTED_REPRESENTATION,
    UNKNOWN_PHYSICAL_SCALE,
    MAPPING_CONSTRAINTS_INCOMPATIBLE,
    GEOMETRY_VALIDATION_FAILED,
    NOT_CONVERGED,
)

__all__ = [
    "PatternSpec", "PhysicalScale", "Orientation", "SurfaceScope",
    "MappingConfig", "ReliefConfig", "QualityLimits",
    "inspect_reference", "ReferenceInspection", "UnresolvedDependencyError",
    "extract_pattern", "ExtractedPattern", "ExtractionError",
    "SurfaceRegion", "MappingPlan", "plan_mapping", "MappingError",
    "measure_distortion_pct",
    "apply_pattern", "apply_appearance", "apply_relief", "AppliedState",
    "ApplicationError",
    "validate_result", "MeasuredValues", "ValidationReport",
    "BoundedPatternFitter", "CorrectionBounds", "FitOutcome",
    "PatternTransferOrchestrator", "TransferResult", "OUTCOME_STATES",
    "ACCEPTED", "MISSING_SOURCE_ASSETS", "UNSUPPORTED_REPRESENTATION",
    "UNKNOWN_PHYSICAL_SCALE", "MAPPING_CONSTRAINTS_INCOMPATIBLE",
    "GEOMETRY_VALIDATION_FAILED", "NOT_CONVERGED",
]
