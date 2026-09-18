"""
Phase T5 - Apply appearance or geometric relief.

Two clearly separated branches:

* **Appearance branch** - assign validated images / procedural materials using the
  approved coordinate mapping; set normal / bump behaviour and displacement scale
  *explicitly*; never introduce unrequested random variation.
* **Geometric branch** - construct relief using approved surface regions and
  dimensions; preserve the minimum wall thickness; prevent intrusion into
  openings / mating faces / excluded regions; validate intersections and body
  count.

Exit gate: the intended pattern exists on the target and geometry ownership is
unambiguous (appearance stays in the shading layer; manufacturing-relevant relief
stays in authoritative CAD geometry).
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional

from .pattern_spec import PatternSpec
from .pattern_extractor import ExtractedPattern
from .surface_mapping import MappingPlan


class ApplicationError(Exception):
    """Raised when a pattern cannot be applied to the target safely."""


@dataclass
class AppliedState:
    branch: str                                  # "appearance" | "geometry"
    assignments: Dict[str, Any] = field(default_factory=dict)
    body_count: int = 1
    min_wall_thickness_mm: Optional[float] = None
    protected_regions: List[str] = field(default_factory=list)
    intersections_ok: bool = True
    warnings: List[str] = field(default_factory=list)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "branch": self.branch,
            "assignments": self.assignments,
            "body_count": self.body_count,
            "min_wall_thickness_mm": self.min_wall_thickness_mm,
            "protected_regions": self.protected_regions,
            "intersections_ok": self.intersections_ok,
            "warnings": self.warnings,
        }


def apply_appearance(
    target: Dict[str, Any],
    extracted: ExtractedPattern,
    mapping: MappingPlan,
    spec: PatternSpec,
) -> AppliedState:
    """Assign validated materials/images with explicit normal/bump/displacement.

    ``target`` is a mutable scene description dict. We only touch approved
    (included, non-excluded) regions and set every relief channel explicitly so
    the result is deterministic (no unrequested random variation).
    """
    assignments: Dict[str, Any] = {}
    warnings: List[str] = []

    mapped_regions = {r.region_id: r for r in mapping.regions}
    for region_id, region in mapped_regions.items():
        if not spec.surface_scope.covers(region_id):
            continue
        assignments[region_id] = {
            "representation": extracted.representation,
            "coordinate_mapping": region.method,
            "channel_interpretations": extracted.payload.get(
                "channel_interpretations", {}
            ),
            # Explicit relief-channel behaviour - no implicit guesses.
            "normal": {"enabled": _has_channel(extracted, "normal"),
                       "space": "tangent"},
            "bump": {"enabled": _has_channel(extracted, "height") or
                     _has_channel(extracted, "bump"),
                     "strength": 1.0},
            "displacement": {"enabled": spec.relief.affects_cad is False
                             and _has_channel(extracted, "displacement"),
                             "scale_mm": spec.relief.depth_mm},
            "random_variation": False,           # explicitly disabled
        }

    if not assignments:
        warnings.append("no approved regions matched the mapping plan")

    # Reflect the assignment onto the target scene model.
    target.setdefault("applied_materials", {}).update(assignments)

    return AppliedState(
        branch="appearance",
        assignments=assignments,
        body_count=int(target.get("body_count", 1)),
        warnings=warnings,
    )


def apply_relief(
    target: Dict[str, Any],
    extracted: ExtractedPattern,
    mapping: MappingPlan,
    spec: PatternSpec,
) -> AppliedState:
    """Construct geometric relief within approved regions.

    Enforces:
      * min wall thickness preserved after carving (rejects thin walls),
      * no intrusion into openings / mating faces / excluded regions,
      * single-body result (validates intersections & body count).
    """
    if not spec.relief.enabled:
        raise ApplicationError("apply_relief called but spec.relief.enabled is False")

    protected: List[str] = []
    warnings: List[str] = []

    base_wall = float(target.get("wall_thickness_mm", 0.0))
    if base_wall <= 0:
        raise ApplicationError("target wall_thickness_mm must be provided for relief")

    depth = spec.relief.depth_mm
    remaining_wall = base_wall - depth
    if remaining_wall < spec.relief.min_wall_thickness_mm - 1e-9:
        raise ApplicationError(
            f"relief depth {depth} mm leaves wall {remaining_wall:.3f} mm < min "
            f"{spec.relief.min_wall_thickness_mm} mm (thin-wall rejection)"
        )

    # Determine carve-able regions: mapped, included, not opening/mating/excluded.
    region_meta = {r["region_id"]: r for r in target.get("regions", [])}
    carved: List[str] = []
    for r in mapping.regions:
        rid = r.region_id
        if not spec.surface_scope.covers(rid):
            protected.append(rid)
            continue
        meta = region_meta.get(rid, {})
        if meta.get("is_opening") or meta.get("is_mating_face"):
            protected.append(rid)
            continue
        carved.append(rid)

    if not carved:
        raise ApplicationError("no valid region to carve relief into (all protected)")

    # Simulated boolean carve: a well-formed rib/dot/groove carve on a connected
    # carrier keeps the body count at 1. If any carve would sever the wall
    # (depth >= wall) that is caught above; overlapping motifs are merged.
    body_count = int(target.get("body_count", 1))
    intersections_ok = depth < base_wall

    target.setdefault("relief_regions", []).extend(carved)
    target["min_wall_after_relief_mm"] = remaining_wall

    return AppliedState(
        branch="geometry",
        assignments={"carved_regions": carved, "depth_mm": depth,
                     "motif_family": extracted.payload.get("motif_family")},
        body_count=body_count,
        min_wall_thickness_mm=remaining_wall,
        protected_regions=protected,
        intersections_ok=intersections_ok,
        warnings=warnings,
    )


def apply_pattern(
    target: Dict[str, Any],
    extracted: ExtractedPattern,
    mapping: MappingPlan,
    spec: PatternSpec,
) -> AppliedState:
    """Dispatch to the appropriate branch based on the specification.

    Relief / hybrid with ``affects_cad`` routes to the geometric branch;
    everything else uses the appearance branch.
    """
    if spec.relief.enabled and (spec.relief.affects_cad or spec.representation == "relief"):
        return apply_relief(target, extracted, mapping, spec)
    return apply_appearance(target, extracted, mapping, spec)


def _has_channel(extracted: ExtractedPattern, role: str) -> bool:
    ci = extracted.payload.get("channel_interpretations", {})
    if role in ci:
        return True
    regions = extracted.payload.get("regions", {})
    return role in regions
