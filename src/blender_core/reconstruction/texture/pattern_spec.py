"""
Phase T2 - Validated pattern specification.

This module defines the authoritative, serialisable description of *what* pattern
is being transferred and *how* it must be mapped and accepted. It mirrors the
geometry workflow's ``models/spec.py`` (pydantic ``BaseModel`` records with
``to_json`` / ``from_json``) but for texture / pattern transfer.

Design principle (Phase T2 exit gate): pattern *identity* is separated from
surface *mapping*, and the whole specification can be validated **without
touching the target**. Missing physical scale or assets are recorded as an
explicit uncertainty / unresolved state - never silently defaulted.
"""
from __future__ import annotations

import json
from typing import Dict, List, Optional, Tuple

from pydantic import BaseModel, Field

# ---------------------------------------------------------------------------
# Controlled vocabularies (kept as module-level literals so extraction, mapping
# and validation code can share a single source of truth).
# ---------------------------------------------------------------------------
RepresentationType = str  # "image" | "procedural" | "relief" | "hybrid"
REPRESENTATION_TYPES = ("image", "procedural", "relief", "hybrid")

UncertaintyLevel = str  # "observed" | "inferred" | "assumed" | "user_supplied"
UNCERTAINTY_LEVELS = ("observed", "inferred", "assumed", "user_supplied", "unknown")

MappingMethod = str
MAPPING_METHODS = (
    "planar",            # planar panel -> planar mapping in physical units
    "cylindrical",       # approximately cylindrical wall -> cylindrical unwrap
    "metric_uv",         # tapered / lofted wall -> metric-aware UV unwrap
    "object_space",      # organic non-directional finish -> object-space projection
    "local_tangent",     # directional motif on curved surface -> local tangent frame
    "surface_distance",  # geometric ribs/dots/grooves -> surface-distance placement
)

SeamPolicy = str
SEAM_POLICIES = ("hidden", "explicit", "none")

MotifFamily = str
MOTIF_FAMILIES = ("rib", "dot", "groove")


class PhysicalScale(BaseModel):
    """Physical scale of the pattern (repeat pitch and motif size)."""
    repeat_pitch_mm: Optional[float] = None      # distance between repeats
    motif_size_mm: Optional[float] = None        # characteristic feature size
    known: bool = False                          # False => Unknown physical scale
    uncertainty: UncertaintyLevel = "unknown"

    def is_known(self) -> bool:
        return bool(self.known and self.repeat_pitch_mm and self.repeat_pitch_mm > 0)


class Orientation(BaseModel):
    """Preferred direction of the pattern plus the surface reference frame."""
    preferred_direction_deg: float = 0.0
    # Which frame ``preferred_direction_deg`` is measured in.
    surface_reference: str = "uv"  # "uv" | "tangent" | "object" | "world"
    directional: bool = True       # False for isotropic / non-directional finishes
    uncertainty: UncertaintyLevel = "assumed"


class SurfaceScope(BaseModel):
    """Included regions and explicit exclusions (openings, mating faces, ...)."""
    included_regions: List[str] = Field(default_factory=list)
    excluded_regions: List[str] = Field(default_factory=list)

    def covers(self, region_id: str) -> bool:
        if region_id in self.excluded_regions:
            return False
        if not self.included_regions:
            return True
        return region_id in self.included_regions


class MappingConfig(BaseModel):
    """Mapping method and seam placement policy."""
    method: MappingMethod = "planar"
    seam_policy: SeamPolicy = "hidden"
    seam_location: Optional[str] = None  # region-relative identifier, e.g. "back_center"
    # Optional per-region overrides: region_id -> MappingMethod
    region_methods: Dict[str, MappingMethod] = Field(default_factory=dict)


class ReliefConfig(BaseModel):
    """Relief (geometric) configuration - only used for relief / hybrid."""
    enabled: bool = False
    depth_mm: float = 0.0
    motif_family: Optional[MotifFamily] = None
    affects_cad: bool = False              # True => relief is manufacturing-relevant
    min_wall_thickness_mm: float = 1.0     # protected minimum wall after carving
    amplitude_bounds_mm: Tuple[float, float] = (0.0, 5.0)


class QualityLimits(BaseModel):
    """Per-metric acceptance limits + which diagnostics are mandatory."""
    pitch_error_pct: float = 10.0
    motif_size_variation_pct: float = 15.0
    direction_error_deg: float = 5.0
    mapping_distortion_pct: float = 10.0
    seam_visibility_max: float = 0.15           # normalised seam discontinuity
    coverage_min_pct: float = 98.0
    exclusion_leakage_max_pct: float = 0.5
    relief_depth_error_pct: float = 15.0
    min_wall_thickness_mm: float = 1.0
    required_diagnostics: List[str] = Field(
        default_factory=lambda: ["checker", "directional_grid"]
    )


class PatternSpec(BaseModel):
    """Top-level, validatable pattern specification.

    Separates *pattern identity* (source, representation, physical scale,
    orientation, relief) from *surface mapping* (scope, mapping) and *acceptance*
    (quality). Can be validated in isolation via :meth:`validate_self`.
    """
    spec_id: str
    source: str = ""                      # provenance of the reference pattern
    representation: RepresentationType = "image"
    physical_scale: PhysicalScale = Field(default_factory=PhysicalScale)
    orientation: Orientation = Field(default_factory=Orientation)
    surface_scope: SurfaceScope = Field(default_factory=SurfaceScope)
    mapping: MappingConfig = Field(default_factory=MappingConfig)
    relief: ReliefConfig = Field(default_factory=ReliefConfig)
    quality: QualityLimits = Field(default_factory=QualityLimits)
    # Free-form uncertainty ledger: field_name -> UncertaintyLevel
    uncertainty_flags: Dict[str, UncertaintyLevel] = Field(default_factory=dict)

    # -- validation ---------------------------------------------------------
    def validate_self(self) -> List[str]:
        """Return a list of specification problems (empty => internally valid).

        This never mutates the target and never invents defaults; it only reports.
        """
        issues: List[str] = []

        if not self.spec_id:
            issues.append("spec_id is required")

        if self.representation not in REPRESENTATION_TYPES:
            issues.append(
                f"representation '{self.representation}' not in {REPRESENTATION_TYPES}"
            )

        if self.mapping.method not in MAPPING_METHODS:
            issues.append(f"mapping.method '{self.mapping.method}' not supported")
        for rid, method in self.mapping.region_methods.items():
            if method not in MAPPING_METHODS:
                issues.append(
                    f"mapping.region_methods['{rid}']='{method}' not supported"
                )

        if self.mapping.seam_policy not in SEAM_POLICIES:
            issues.append(f"mapping.seam_policy '{self.mapping.seam_policy}' invalid")
        if self.mapping.seam_policy == "hidden" and not self.mapping.seam_location:
            issues.append("seam_policy 'hidden' requires an explicit seam_location")

        # Physical scale must be known for anything but pure object-space finishes.
        if not self.physical_scale.is_known() and self.mapping.method != "object_space":
            issues.append(
                "physical scale is unknown; cannot map with physical pitch "
                "(mark known=True with repeat_pitch_mm, or use object_space)"
            )

        # Overlap between included and excluded scope is contradictory.
        overlap = set(self.surface_scope.included_regions) & set(
            self.surface_scope.excluded_regions
        )
        if overlap:
            issues.append(f"regions both included and excluded: {sorted(overlap)}")

        # Relief consistency.
        if self.representation in ("relief", "hybrid"):
            if not self.relief.enabled:
                issues.append(
                    "representation is relief/hybrid but relief.enabled is False"
                )
            if self.relief.motif_family and self.relief.motif_family not in MOTIF_FAMILIES:
                issues.append(
                    f"relief.motif_family '{self.relief.motif_family}' unsupported "
                    f"(start narrow: {MOTIF_FAMILIES})"
                )
            if self.relief.enabled and self.relief.depth_mm <= 0:
                issues.append("relief.enabled but depth_mm <= 0")
            lo, hi = self.relief.amplitude_bounds_mm
            if lo > hi:
                issues.append("relief.amplitude_bounds_mm has lo > hi")

        # Quality limits sanity.
        if not (0 < self.quality.coverage_min_pct <= 100):
            issues.append("quality.coverage_min_pct must be in (0, 100]")

        return issues

    def is_valid(self) -> bool:
        return not self.validate_self()

    # -- (de)serialisation --------------------------------------------------
    def to_json(self, path: str) -> None:
        with open(path, "w") as f:
            f.write(self.model_dump_json(indent=2))

    @classmethod
    def from_json(cls, path: str) -> "PatternSpec":
        with open(path, "r") as f:
            data = json.load(f)
        return cls(**data)

    def cache_signature(self) -> Dict[str, object]:
        """Deterministic, order-independent view of the fields that affect a build.

        Used by the orchestrator's cache key (Phase T7).
        """
        return json.loads(self.model_dump_json())
