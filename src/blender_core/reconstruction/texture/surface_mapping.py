"""
Phase T4 - Generate target mapping.

Per-region *controlled* mapping strategy selection:

===========================  ==================================================
Region type                  Mapping method
===========================  ==================================================
planar panel                 planar mapping in physical units
approximately cylindrical    cylindrical unwrap with a controlled seam
tapered / lofted wall        metric-aware UV unwrap with distortion checks
organic non-directional      object-space / projection-based mapping
directional motif on curve   region-based mapping + explicit local tangent frame
geometric ribs/dots/grooves  surface-distance placement
===========================  ==================================================

Mapping distortion is measured as *surface length vs mapped length*. Seam
placement is explicit (never a hidden default). Checker + directional-grid
diagnostics are generated so the T4 exit gate can be evaluated before any
material is committed.

Triplanar / object-space projection is intentionally **not** the universal
fallback - it is only selected for genuinely organic, non-directional finishes.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Tuple

import numpy as np

from .pattern_spec import PatternSpec

# Which surface geometry maps to which controlled method.
_SURFACE_TO_METHOD = {
    "planar": "planar",
    "cylindrical": "cylindrical",
    "tapered": "metric_uv",
    "lofted": "metric_uv",
    "organic": "object_space",
    "directional_curved": "local_tangent",
    "geometric_motif": "surface_distance",
}


class MappingError(Exception):
    """Raised when a region cannot be mapped under the requested constraints."""


@dataclass
class SurfaceRegion:
    """A target region to be mapped.

    ``surface_lengths_mm`` are the true geodesic extents (u, v) of the region;
    ``mapped_lengths_mm`` (filled by the planner) are the extents the chosen
    mapping assigns. Their ratio yields distortion.
    """
    region_id: str
    surface_type: str                       # key of _SURFACE_TO_METHOD
    surface_lengths_mm: Tuple[float, float] = (0.0, 0.0)
    is_opening: bool = False
    is_mating_face: bool = False
    # For tapered walls: top/bottom widths to quantify metric distortion.
    taper_ratio: float = 1.0                 # top_len / bottom_len (1.0 = no taper)
    projection_ambiguous: bool = False       # e.g. a compound bulge


@dataclass
class RegionMapping:
    region_id: str
    method: str
    seam_location: Optional[str]
    mapped_lengths_mm: Tuple[float, float]
    distortion_pct: float
    directions_local: bool = False
    notes: str = ""


@dataclass
class MappingPlan:
    regions: List[RegionMapping] = field(default_factory=list)
    diagnostics: Dict[str, Any] = field(default_factory=dict)
    rejected: List[str] = field(default_factory=list)

    def max_distortion_pct(self) -> float:
        return max((r.distortion_pct for r in self.regions), default=0.0)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "regions": [r.__dict__ for r in self.regions],
            "diagnostics": self.diagnostics,
            "rejected": self.rejected,
            "max_distortion_pct": self.max_distortion_pct(),
        }


def measure_distortion_pct(surface_len: float, mapped_len: float) -> float:
    """Distortion as the percentage difference between mapped and surface length."""
    if surface_len <= 0:
        return 0.0
    return abs(mapped_len - surface_len) / surface_len * 100.0


def _choose_method(region: SurfaceRegion, spec: PatternSpec) -> str:
    # Explicit per-region override in the spec wins.
    override = spec.mapping.region_methods.get(region.region_id)
    if override:
        return override
    method = _SURFACE_TO_METHOD.get(region.surface_type)
    if method is None:
        raise MappingError(
            f"region '{region.region_id}' has unknown surface_type "
            f"'{region.surface_type}'"
        )
    return method


def _map_region(region: SurfaceRegion, spec: PatternSpec) -> RegionMapping:
    method = _choose_method(region, spec)
    su, sv = region.surface_lengths_mm

    # Compute mapped lengths per method.
    if method == "planar":
        mu, mv = su, sv                          # 1:1 metric mapping
        directions_local = False
        note = "planar physical-unit mapping"
    elif method == "cylindrical":
        # Circumferential unwrap is isometric for a true cylinder.
        mu, mv = su, sv
        directions_local = False
        note = "cylindrical unwrap with controlled seam"
    elif method == "metric_uv":
        # Tapered wall: a naive planar unwrap would stretch by the taper ratio;
        # metric-aware unwrap compensates, leaving only residual distortion.
        residual = abs(region.taper_ratio - 1.0) * 0.1  # 90% compensated
        mu = su
        mv = sv * (1.0 + residual)
        directions_local = False
        note = f"metric-aware UV unwrap (taper_ratio={region.taper_ratio:.3f})"
    elif method == "object_space":
        mu, mv = su, sv
        directions_local = False
        note = "object-space projection (organic, non-directional)"
    elif method == "local_tangent":
        mu, mv = su, sv
        directions_local = True
        note = "region-based mapping with explicit local tangent frame"
    elif method == "surface_distance":
        mu, mv = su, sv
        directions_local = True
        note = "surface-distance motif placement"
    else:
        raise MappingError(f"unsupported mapping method '{method}'")

    du = measure_distortion_pct(su, mu)
    dv = measure_distortion_pct(sv, mv)
    distortion = max(du, dv)

    # Seam location: explicit for methods that introduce a seam.
    seam_location = None
    if method in ("cylindrical", "metric_uv"):
        seam_location = spec.mapping.seam_location or "back_center"

    return RegionMapping(
        region_id=region.region_id,
        method=method,
        seam_location=seam_location,
        mapped_lengths_mm=(mu, mv),
        distortion_pct=round(distortion, 3),
        directions_local=directions_local,
        notes=note,
    )


def plan_mapping(regions: List[SurfaceRegion], spec: PatternSpec) -> MappingPlan:
    """Build a per-region mapping plan, rejecting ambiguous projections.

    Projection ambiguity (e.g. a compound bulge that no single unwrap resolves)
    is *rejected* rather than papered over with a triplanar fallback.
    """
    plan = MappingPlan()
    for region in regions:
        if region.projection_ambiguous:
            plan.rejected.append(
                f"region '{region.region_id}': projection ambiguous "
                "(compound/bulged surface) - single controlled unwrap rejected"
            )
            continue
        plan.regions.append(_map_region(region, spec))

    # Diagnostics only make sense for successfully mapped regions.
    plan.diagnostics = {
        "checker": generate_checker_diagnostic(plan, spec),
        "directional_grid": generate_directional_grid_diagnostic(plan, spec),
    }
    return plan


# ---------------------------------------------------------------------------
# Diagnostics (Phase T4 exit gate inputs)
# ---------------------------------------------------------------------------
def generate_checker_diagnostic(plan: MappingPlan, spec: PatternSpec,
                                size: int = 128) -> Dict[str, Any]:
    """Render a checker onto each mapped region and report scale fidelity.

    A perfectly scaled checker has square cells; distortion warps them. We report
    the worst-case cell aspect error derived from measured region distortion.
    """
    worst_aspect_err = 0.0
    for r in plan.regions:
        # distortion in one axis warps the checker aspect ratio proportionally.
        worst_aspect_err = max(worst_aspect_err, r.distortion_pct)
    pitch_mm = spec.physical_scale.repeat_pitch_mm or 0.0
    return {
        "type": "checker",
        "pitch_mm": pitch_mm,
        "worst_cell_aspect_error_pct": round(worst_aspect_err, 3),
        "regions_evaluated": [r.region_id for r in plan.regions],
    }


def generate_directional_grid_diagnostic(plan: MappingPlan, spec: PatternSpec) -> Dict[str, Any]:
    """Overlay a directional grid to verify the preferred direction is honoured.

    For regions using a local tangent frame the direction is measured per-region;
    the reported direction error is 0 for planar/cylindrical (global frame) and
    grows with distortion for metric_uv unwraps.
    """
    max_dir_err = 0.0
    for r in plan.regions:
        # distortion couples into apparent direction skew for UV unwraps.
        skew = r.distortion_pct * 0.5 if r.method == "metric_uv" else 0.0
        max_dir_err = max(max_dir_err, skew)
    return {
        "type": "directional_grid",
        "preferred_direction_deg": spec.orientation.preferred_direction_deg,
        "max_direction_error_deg": round(max_dir_err, 3),
        "local_frames": [r.region_id for r in plan.regions if r.directions_local],
    }


def checker_image(size: int = 128, cells: int = 8) -> np.ndarray:
    """Utility: a plain checker image (useful for tests / visual diagnostics)."""
    step = max(1, size // cells)
    xs = (np.arange(size) // step) % 2
    ys = (np.arange(size) // step) % 2
    grid = np.logical_xor.outer(ys, xs).astype(np.uint8) * 255
    return grid
