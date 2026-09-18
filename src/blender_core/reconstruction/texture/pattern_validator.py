"""
Phase T6 (measurement half) - Automated validation.

Measure the applied result against the specification and per-metric acceptance
limits:

* physical repeat spacing (pitch error)
* motif size variation
* direction error
* mapping distortion
* seam discontinuity
* coverage + excluded-region leakage
* relief depth
* wall thickness after geometric edits

Acceptance requires **both** numerical checks *and* diagnostic renders - a purely
numerical pass is not sufficient (mirrors the geometry workflow, which requires
image-space discrepancy in addition to geometry gates).
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional

from .pattern_spec import PatternSpec
from .surface_mapping import MappingPlan
from .pattern_applicator import AppliedState


@dataclass
class MetricResult:
    name: str
    measured: float
    limit: float
    unit: str
    passed: bool

    def to_dict(self) -> Dict[str, Any]:
        return self.__dict__


@dataclass
class ValidationReport:
    metrics: List[MetricResult] = field(default_factory=list)
    numerical_passed: bool = False
    render_diagnostics_present: bool = False
    accepted: bool = False
    missing_diagnostics: List[str] = field(default_factory=list)
    notes: List[str] = field(default_factory=list)

    def failed_metrics(self) -> List[str]:
        return [m.name for m in self.metrics if not m.passed]

    def to_dict(self) -> Dict[str, Any]:
        return {
            "metrics": [m.to_dict() for m in self.metrics],
            "numerical_passed": self.numerical_passed,
            "render_diagnostics_present": self.render_diagnostics_present,
            "accepted": self.accepted,
            "failed_metrics": self.failed_metrics(),
            "missing_diagnostics": self.missing_diagnostics,
            "notes": self.notes,
        }


@dataclass
class MeasuredValues:
    """Observed measurements from the applied result (supplied by the caller /
    an adapter that samples the target)."""
    pitch_mm: Optional[float] = None
    motif_size_variation_pct: float = 0.0
    direction_error_deg: float = 0.0
    seam_discontinuity: float = 0.0
    coverage_pct: float = 100.0
    exclusion_leakage_pct: float = 0.0
    relief_depth_mm: Optional[float] = None
    wall_thickness_mm: Optional[float] = None


def validate_result(
    spec: PatternSpec,
    mapping: MappingPlan,
    applied: AppliedState,
    measured: MeasuredValues,
    render_diagnostics: Optional[Dict[str, Any]] = None,
) -> ValidationReport:
    """Compare measured values against the spec's per-metric acceptance limits.

    ``render_diagnostics`` must contain the diagnostics named in
    ``spec.quality.required_diagnostics`` for the result to be accepted.
    """
    q = spec.quality
    metrics: List[MetricResult] = []
    notes: List[str] = []

    # -- pitch error --------------------------------------------------------
    if spec.physical_scale.is_known() and measured.pitch_mm is not None:
        target_pitch = spec.physical_scale.repeat_pitch_mm
        pitch_err = abs(measured.pitch_mm - target_pitch) / target_pitch * 100.0
        metrics.append(MetricResult("pitch_error", round(pitch_err, 3),
                                    q.pitch_error_pct, "%",
                                    pitch_err <= q.pitch_error_pct))
    elif spec.mapping.method != "object_space":
        notes.append("pitch not measurable (unknown physical scale)")

    # -- motif size variation ----------------------------------------------
    metrics.append(MetricResult(
        "motif_size_variation", round(measured.motif_size_variation_pct, 3),
        q.motif_size_variation_pct, "%",
        measured.motif_size_variation_pct <= q.motif_size_variation_pct))

    # -- direction error ----------------------------------------------------
    if spec.orientation.directional:
        metrics.append(MetricResult(
            "direction_error", round(measured.direction_error_deg, 3),
            q.direction_error_deg, "deg",
            measured.direction_error_deg <= q.direction_error_deg))

    # -- mapping distortion (from the plan) --------------------------------
    dist = mapping.max_distortion_pct()
    metrics.append(MetricResult("mapping_distortion", round(dist, 3),
                                q.mapping_distortion_pct, "%",
                                dist <= q.mapping_distortion_pct))

    # -- seam discontinuity -------------------------------------------------
    metrics.append(MetricResult("seam_discontinuity",
                                round(measured.seam_discontinuity, 4),
                                q.seam_visibility_max, "norm",
                                measured.seam_discontinuity <= q.seam_visibility_max))

    # -- coverage -----------------------------------------------------------
    metrics.append(MetricResult("coverage", round(measured.coverage_pct, 3),
                                q.coverage_min_pct, "%",
                                measured.coverage_pct >= q.coverage_min_pct))

    # -- excluded-region leakage -------------------------------------------
    metrics.append(MetricResult("exclusion_leakage",
                                round(measured.exclusion_leakage_pct, 4),
                                q.exclusion_leakage_max_pct, "%",
                                measured.exclusion_leakage_pct <= q.exclusion_leakage_max_pct))

    # -- relief depth + wall thickness (geometric branch only) -------------
    if applied.branch == "geometry":
        if measured.relief_depth_mm is not None and spec.relief.depth_mm > 0:
            depth_err = abs(measured.relief_depth_mm - spec.relief.depth_mm) \
                / spec.relief.depth_mm * 100.0
            metrics.append(MetricResult("relief_depth_error", round(depth_err, 3),
                                        q.relief_depth_error_pct, "%",
                                        depth_err <= q.relief_depth_error_pct))
        wall = measured.wall_thickness_mm
        if wall is None:
            wall = applied.min_wall_thickness_mm
        if wall is not None:
            metrics.append(MetricResult("min_wall_thickness", round(wall, 4),
                                        q.min_wall_thickness_mm, "mm",
                                        wall >= q.min_wall_thickness_mm))

    numerical_passed = all(m.passed for m in metrics)

    # -- render diagnostics requirement ------------------------------------
    render_diagnostics = render_diagnostics or {}
    missing = [d for d in q.required_diagnostics if d not in render_diagnostics]
    render_present = not missing

    accepted = numerical_passed and render_present

    return ValidationReport(
        metrics=metrics,
        numerical_passed=numerical_passed,
        render_diagnostics_present=render_present,
        accepted=accepted,
        missing_diagnostics=missing,
        notes=notes,
    )
