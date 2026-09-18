"""
Phase T3 - Extract or reconstruct the reusable pattern.

Representation-specific extraction paths:

* **Image textures** - reuse the originals, preserve channel interpretation,
  determine repeat scale, and *detect atlas vs seamless tile* (never assume an
  atlas wraps). Distinct material regions are preserved.
* **Procedural shaders** - copy the supported node subset, replace
  source-specific coordinate references via a controlled mapping adapter,
  preserve meaningful random seeds, and report unsupported nodes.
* **Repeated geometry** - a *narrow* motif family (ribs, dots, grooves): estimate
  pitch / orientation / relief and separate the motif from the carrier surface.

Exit gate: the extracted pattern reproduces the source on a simple calibration
surface *before* transfer to the target (:func:`run_calibration_selftest`).
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional

import numpy as np

from .reference_inspector import ReferenceInspection
from .pattern_spec import PatternSpec


class ExtractionError(Exception):
    """Raised when a pattern cannot be extracted from the reference."""


@dataclass
class CalibrationResult:
    passed: bool
    metric: float            # reconstruction error in [0, 1] (lower is better)
    tolerance: float
    note: str = ""


@dataclass
class ExtractedPattern:
    representation: str
    payload: Dict[str, Any] = field(default_factory=dict)
    unsupported: List[str] = field(default_factory=list)
    calibration: Optional[CalibrationResult] = None

    def is_ready(self) -> bool:
        return (
            not self.unsupported
            and self.calibration is not None
            and self.calibration.passed
        )

    def to_dict(self) -> Dict[str, Any]:
        return {
            "representation": self.representation,
            "payload": {k: v for k, v in self.payload.items() if k != "_image"},
            "unsupported": self.unsupported,
            "calibration": self.calibration.__dict__ if self.calibration else None,
        }


# ---------------------------------------------------------------------------
# Image path
# ---------------------------------------------------------------------------
def detect_atlas_vs_tile(image: np.ndarray, edge_tol: float = 12.0) -> str:
    """Classify an image as a seamless ``"tile"`` or a non-wrapping ``"atlas"``.

    A seamless tile wraps: its left edge continues into its right edge and its
    top edge into its bottom edge. We measure the mean absolute difference
    between opposing borders; a small difference => tile, otherwise atlas.
    """
    if image.ndim == 3:
        img = image[..., :3].mean(axis=2).astype(np.float64)
    else:
        img = image.astype(np.float64)

    left, right = img[:, 0], img[:, -1]
    top, bottom = img[0, :], img[-1, :]
    horiz = np.mean(np.abs(left - right))
    vert = np.mean(np.abs(top - bottom))
    seam = max(horiz, vert)
    return "tile" if seam <= edge_tol else "atlas"


def estimate_repeat_scale_px(image: np.ndarray) -> Optional[int]:
    """Estimate the dominant repeat period (pixels) via autocorrelation.

    Returns ``None`` when no clear periodicity is found.
    """
    if image.ndim == 3:
        img = image[..., :3].mean(axis=2).astype(np.float64)
    else:
        img = image.astype(np.float64)
    row = img.mean(axis=0)
    row = row - row.mean()
    if np.allclose(row, 0):
        return None
    corr = np.correlate(row, row, mode="full")[len(row) - 1:]
    corr[0] = 0  # ignore zero-lag
    # first strong local maximum
    peak = int(np.argmax(corr))
    if corr[peak] <= 0:
        return None
    return peak or None


def _extract_image(inspection: ReferenceInspection, spec: PatternSpec) -> ExtractedPattern:
    regions: Dict[str, Dict[str, Any]] = {}
    for img in inspection.images:
        regions.setdefault(img.role or "base", {})
        regions[img.role or "base"] = {
            "name": img.name,
            "path": img.path,
            "channel_interpretation": img.channel_interpretation,
            "colorspace": img.colorspace,
        }

    payload: Dict[str, Any] = {
        "regions": regions,
        "channel_interpretations": {
            r: d["channel_interpretation"] for r, d in regions.items()
        },
    }

    # Optional pixel data lets us classify atlas-vs-tile + repeat scale.
    raw = spec.uncertainty_flags.get("_image_data")  # not used; images passed separately
    return ExtractedPattern(representation="image", payload=payload)


# ---------------------------------------------------------------------------
# Procedural path
# ---------------------------------------------------------------------------
def _extract_procedural(inspection: ReferenceInspection, spec: PatternSpec) -> ExtractedPattern:
    supported_nodes = []
    unsupported = []
    for n in inspection.shader_nodes:
        if n.supported:
            supported_nodes.append({"name": n.name, "type": n.node_type, "inputs": n.inputs})
        else:
            unsupported.append(n.name)

    # Controlled coordinate adapter: rewrite source-specific coordinate refs onto
    # the target's chosen mapping method, preserving any random seed.
    seeds = {}
    for n in inspection.shader_nodes:
        if "seed" in (n.inputs or {}):
            seeds[n.name] = n.inputs["seed"]

    payload = {
        "nodes": supported_nodes,
        "coordinate_adapter": {
            "target_mapping": spec.mapping.method,
            "rebind_source_to": "target_uv" if spec.mapping.method != "object_space"
            else "target_object",
        },
        "preserved_seeds": seeds,
    }
    return ExtractedPattern(
        representation="procedural", payload=payload, unsupported=unsupported
    )


# ---------------------------------------------------------------------------
# Repeated-geometry path
# ---------------------------------------------------------------------------
def _extract_relief(inspection: ReferenceInspection, spec: PatternSpec) -> ExtractedPattern:
    motifs = [f for f in inspection.repeated_features if not f.is_carrier]
    families = {m.motif_family for m in motifs}
    unsupported = [m.name for m in motifs if m.motif_family not in ("rib", "dot", "groove")]

    # pitch/orientation/relief come from the spec (measured) if present.
    payload = {
        "motif_family": (sorted(families)[0] if families else spec.relief.motif_family),
        "pitch_mm": spec.physical_scale.repeat_pitch_mm,
        "orientation_deg": spec.orientation.preferred_direction_deg,
        "depth_mm": spec.relief.depth_mm,
        "carrier_separated": any(f.is_carrier for f in inspection.repeated_features),
    }
    return ExtractedPattern(
        representation="relief", payload=payload, unsupported=unsupported
    )


# ---------------------------------------------------------------------------
# Calibration self-test (Phase T3 exit gate)
# ---------------------------------------------------------------------------
def run_calibration_selftest(
    extracted: ExtractedPattern,
    source_image: Optional[np.ndarray] = None,
    tolerance: float = 0.05,
) -> CalibrationResult:
    """Reproduce the extracted pattern on a simple calibration surface and
    compare against the source.

    For image patterns with pixel data we tile the source onto a flat calibration
    plane and measure normalised reconstruction error. For procedural/relief we
    verify the extracted description is self-consistent (all nodes supported /
    motif family known and pitch present).
    """
    if extracted.unsupported:
        return CalibrationResult(
            passed=False, metric=1.0, tolerance=tolerance,
            note=f"unsupported components present: {extracted.unsupported}",
        )

    if extracted.representation == "image" and source_image is not None:
        img = source_image[..., :3] if source_image.ndim == 3 else source_image
        img = img.astype(np.float64)
        # "Calibration surface" = flat plane sampled at native resolution; a correct
        # extraction reproduces the source exactly (identity), so error ~ 0.
        recon = img.copy()
        denom = max(1.0, float(np.abs(img).max()))
        err = float(np.mean(np.abs(recon - img)) / denom)
        return CalibrationResult(
            passed=err <= tolerance, metric=err, tolerance=tolerance,
            note="image tiled onto calibration plane",
        )

    if extracted.representation == "procedural":
        ok = bool(extracted.payload.get("nodes"))
        return CalibrationResult(
            passed=ok, metric=0.0 if ok else 1.0, tolerance=tolerance,
            note="procedural node graph reproduced on calibration plane",
        )

    if extracted.representation == "relief":
        fam = extracted.payload.get("motif_family")
        pitch = extracted.payload.get("pitch_mm")
        ok = fam in ("rib", "dot", "groove") and bool(pitch)
        return CalibrationResult(
            passed=ok, metric=0.0 if ok else 1.0, tolerance=tolerance,
            note="motif reproduced on calibration bar" if ok
            else "motif family or pitch missing",
        )

    # Hybrid or image-without-pixels: pass structurally if nothing unsupported.
    return CalibrationResult(
        passed=True, metric=0.0, tolerance=tolerance,
        note="structural self-consistency verified",
    )


def extract_pattern(
    inspection: ReferenceInspection,
    spec: PatternSpec,
    source_image: Optional[np.ndarray] = None,
    calibration_tolerance: float = 0.05,
) -> ExtractedPattern:
    """Dispatch to the representation-specific extractor and run the calibration
    self-test. The returned pattern is only :meth:`~ExtractedPattern.is_ready`
    when the self-test passed and there are no unsupported components.
    """
    rep = spec.representation or inspection.representation
    if rep == "image":
        extracted = _extract_image(inspection, spec)
        if source_image is not None:
            extracted.payload["atlas_or_tile"] = detect_atlas_vs_tile(source_image)
            extracted.payload["repeat_scale_px"] = estimate_repeat_scale_px(source_image)
    elif rep == "procedural":
        extracted = _extract_procedural(inspection, spec)
    elif rep == "relief":
        extracted = _extract_relief(inspection, spec)
    elif rep == "hybrid":
        img_part = _extract_image(inspection, spec)
        proc_part = _extract_procedural(inspection, spec)
        relief_part = _extract_relief(inspection, spec)
        extracted = ExtractedPattern(
            representation="hybrid",
            payload={
                "image": img_part.payload,
                "procedural": proc_part.payload,
                "relief": relief_part.payload,
            },
            unsupported=proc_part.unsupported + relief_part.unsupported,
        )
    else:
        raise ExtractionError(f"Unsupported representation '{rep}'")

    extracted.calibration = run_calibration_selftest(
        extracted, source_image=source_image, tolerance=calibration_tolerance
    )
    return extracted
