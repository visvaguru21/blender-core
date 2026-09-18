"""
Phase T7 - Transactional integration.

Owns the transactional texture/pattern-transfer pipeline, mirroring the geometry
:class:`ReconstructionOrchestrator`:

    validate source assets + pattern spec
      -> preserve accepted state (snapshot for rollback)
      -> extract pattern (+ calibration self-test)
      -> generate mapping -> run mapping checks
      -> apply pattern -> run material / geometry checks
      -> render diagnostics
      -> validate -> bounded correction (fitter) -> accept or roll back

Outcome states are retained separately (never collapsed into a generic failure):

    Accepted, MissingSourceAssets, UnsupportedRepresentation, UnknownPhysicalScale,
    MappingConstraintsIncompatible, GeometryValidationFailed, NotConverged

Results are cached only when the source assets, target geometry, mapping,
material configuration and render settings all match (Phase T7 caching rule).
"""
from __future__ import annotations

import copy
import hashlib
import json
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional

from .reference_inspector import inspect_reference, UnresolvedDependencyError
from .pattern_spec import PatternSpec
from .pattern_extractor import extract_pattern, ExtractionError
from .surface_mapping import SurfaceRegion, plan_mapping, MappingError
from .pattern_applicator import apply_pattern, ApplicationError
from .pattern_validator import MeasuredValues, validate_result
from .pattern_fitter import BoundedPatternFitter, CorrectionBounds, MeasureFn

# -- outcome states ---------------------------------------------------------
ACCEPTED = "Accepted"
MISSING_SOURCE_ASSETS = "Missing source assets"
UNSUPPORTED_REPRESENTATION = "Unsupported representation"
UNKNOWN_PHYSICAL_SCALE = "Unknown physical scale"
MAPPING_CONSTRAINTS_INCOMPATIBLE = "Mapping constraints incompatible"
GEOMETRY_VALIDATION_FAILED = "Geometry validation failed"
NOT_CONVERGED = "Not converged"

OUTCOME_STATES = (
    ACCEPTED,
    MISSING_SOURCE_ASSETS,
    UNSUPPORTED_REPRESENTATION,
    UNKNOWN_PHYSICAL_SCALE,
    MAPPING_CONSTRAINTS_INCOMPATIBLE,
    GEOMETRY_VALIDATION_FAILED,
    NOT_CONVERGED,
)


@dataclass
class TransferResult:
    status: str
    spec_id: str
    stages: Dict[str, str] = field(default_factory=dict)
    failure_reason: str = ""
    report: Dict[str, Any] = field(default_factory=dict)
    rolled_back: bool = False
    from_cache: bool = False

    def to_dict(self) -> Dict[str, Any]:
        return {
            "status": self.status,
            "spec_id": self.spec_id,
            "stages": self.stages,
            "failure_reason": self.failure_reason,
            "report": self.report,
            "rolled_back": self.rolled_back,
            "from_cache": self.from_cache,
        }


class PatternTransferOrchestrator:
    """Transactional orchestration for texture/pattern transfer."""

    def __init__(self) -> None:
        self._cache: Dict[str, TransferResult] = {}

    # -- caching ------------------------------------------------------------
    @staticmethod
    def _cache_key(
        reference: Dict[str, Any],
        spec: PatternSpec,
        target: Dict[str, Any],
        regions: List[SurfaceRegion],
        render_settings: Dict[str, Any],
    ) -> str:
        payload = {
            "reference": reference,
            "spec": spec.cache_signature(),
            "target_geometry": {
                k: target.get(k)
                for k in ("body_count", "wall_thickness_mm", "regions", "geometry_hash")
            },
            "mapping_regions": [r.__dict__ for r in regions],
            "render_settings": render_settings,
        }
        blob = json.dumps(payload, sort_keys=True, default=str)
        return hashlib.sha256(blob.encode("utf-8")).hexdigest()

    # -- pipeline -----------------------------------------------------------
    def run(
        self,
        reference: Dict[str, Any],
        spec: PatternSpec,
        target: Dict[str, Any],
        regions: List[SurfaceRegion],
        source_image=None,
        measured: Optional[MeasuredValues] = None,
        render_diagnostics: Optional[Dict[str, Any]] = None,
        render_settings: Optional[Dict[str, Any]] = None,
        fitter_bounds: Optional[Dict[str, CorrectionBounds]] = None,
        measure_fn: Optional[MeasureFn] = None,
        use_cache: bool = True,
    ) -> TransferResult:
        render_settings = render_settings or {}
        key = self._cache_key(reference, spec, target, regions, render_settings)
        if use_cache and key in self._cache:
            cached = copy.deepcopy(self._cache[key])
            cached.from_cache = True
            return cached

        stages: Dict[str, str] = {}
        # Snapshot for rollback (preserve accepted state).
        snapshot = copy.deepcopy(target)

        def _finalize(result: TransferResult) -> TransferResult:
            if use_cache:
                self._cache[key] = copy.deepcopy(result)
            return result

        # --- Stage 1: validate source assets + spec ------------------------
        spec_issues = spec.validate_self()
        if any("physical scale is unknown" in s for s in spec_issues):
            stages["spec_validation"] = "FAIL"
            return _finalize(TransferResult(
                UNKNOWN_PHYSICAL_SCALE, spec.spec_id, stages,
                "; ".join(spec_issues), {"spec_issues": spec_issues}))
        if spec_issues:
            stages["spec_validation"] = "FAIL"
            return _finalize(TransferResult(
                MAPPING_CONSTRAINTS_INCOMPATIBLE, spec.spec_id, stages,
                "; ".join(spec_issues), {"spec_issues": spec_issues}))
        stages["spec_validation"] = "PASS"

        inspection = inspect_reference(reference)
        if not inspection.is_transferable():
            deps = inspection.unresolved_dependencies
            stages["asset_inspection"] = "FAIL"
            if any("unsupported type" in d for d in deps):
                status = UNSUPPORTED_REPRESENTATION
            else:
                status = MISSING_SOURCE_ASSETS
            return _finalize(TransferResult(
                status, spec.spec_id, stages, "; ".join(deps),
                {"unresolved_dependencies": deps}))
        stages["asset_inspection"] = "PASS"

        # --- Stage 2: extract pattern (+ calibration self-test) -----------
        try:
            extracted = extract_pattern(inspection, spec, source_image=source_image)
        except ExtractionError as e:
            stages["extraction"] = "FAIL"
            return _finalize(TransferResult(
                UNSUPPORTED_REPRESENTATION, spec.spec_id, stages, str(e)))
        if extracted.unsupported:
            stages["extraction"] = "FAIL"
            return _finalize(TransferResult(
                UNSUPPORTED_REPRESENTATION, spec.spec_id, stages,
                f"unsupported components: {extracted.unsupported}",
                {"extracted": extracted.to_dict()}))
        if not (extracted.calibration and extracted.calibration.passed):
            stages["extraction"] = "FAIL"
            return _finalize(TransferResult(
                NOT_CONVERGED, spec.spec_id, stages,
                "calibration self-test failed",
                {"extracted": extracted.to_dict()}))
        stages["extraction"] = "PASS"

        # --- Stage 3: generate mapping + mapping checks -------------------
        try:
            mapping = plan_mapping(regions, spec)
        except MappingError as e:
            stages["mapping"] = "FAIL"
            return _finalize(TransferResult(
                MAPPING_CONSTRAINTS_INCOMPATIBLE, spec.spec_id, stages, str(e)))
        if mapping.rejected or not mapping.regions:
            stages["mapping"] = "FAIL"
            return _finalize(TransferResult(
                MAPPING_CONSTRAINTS_INCOMPATIBLE, spec.spec_id, stages,
                "; ".join(mapping.rejected) or "no mappable regions",
                {"mapping": mapping.to_dict()}))
        if mapping.max_distortion_pct() > spec.quality.mapping_distortion_pct:
            stages["mapping"] = "FAIL"
            return _finalize(TransferResult(
                MAPPING_CONSTRAINTS_INCOMPATIBLE, spec.spec_id, stages,
                f"mapping distortion {mapping.max_distortion_pct():.2f}% exceeds "
                f"limit {spec.quality.mapping_distortion_pct}%",
                {"mapping": mapping.to_dict()}))
        stages["mapping"] = "PASS"

        # --- Stage 4: apply pattern + material/geometry checks -----------
        try:
            applied = apply_pattern(target, extracted, mapping, spec)
        except ApplicationError as e:
            self._rollback(target, snapshot)
            stages["apply"] = "FAIL"
            return _finalize(TransferResult(
                GEOMETRY_VALIDATION_FAILED, spec.spec_id, stages, str(e),
                rolled_back=True))
        if applied.branch == "geometry" and (
            applied.body_count != 1 or not applied.intersections_ok
        ):
            self._rollback(target, snapshot)
            stages["apply"] = "FAIL"
            return _finalize(TransferResult(
                GEOMETRY_VALIDATION_FAILED, spec.spec_id, stages,
                f"geometry check failed (body_count={applied.body_count}, "
                f"intersections_ok={applied.intersections_ok})",
                {"applied": applied.to_dict()}, rolled_back=True))
        stages["apply"] = "PASS"

        # --- Stage 5: render diagnostics ---------------------------------
        render_diagnostics = render_diagnostics or dict(mapping.diagnostics)
        stages["render_diagnostics"] = "PASS"

        # --- Stage 6: validate -------------------------------------------
        measured = measured or MeasuredValues(
            pitch_mm=spec.physical_scale.repeat_pitch_mm,
            relief_depth_mm=spec.relief.depth_mm if applied.branch == "geometry" else None,
            wall_thickness_mm=applied.min_wall_thickness_mm,
        )
        report = validate_result(spec, mapping, applied, measured,
                                 render_diagnostics=render_diagnostics)

        if report.accepted:
            stages["validation"] = "PASS"
            return _finalize(TransferResult(
                ACCEPTED, spec.spec_id, stages, "",
                {"validation": report.to_dict(), "applied": applied.to_dict(),
                 "mapping": mapping.to_dict(), "extracted": extracted.to_dict()}))

        # --- Stage 7: bounded correction (fitter) ------------------------
        if fitter_bounds and measure_fn:
            fitter = BoundedPatternFitter(
                spec, applied, measure_fn, fitter_bounds,
                render_diagnostics=render_diagnostics)
            outcome = fitter.fit()
            if outcome.accepted:
                stages["validation"] = "PASS"
                stages["fitting"] = "PASS"
                return _finalize(TransferResult(
                    ACCEPTED, spec.spec_id, stages, "",
                    {"validation": outcome.final_report.to_dict(),
                     "corrections": outcome.corrections,
                     "applied": applied.to_dict()}))
            stages["fitting"] = "FAIL"

        # Not accepted (with or without fitting): roll back and report.
        self._rollback(target, snapshot)
        stages["validation"] = "FAIL"
        return _finalize(TransferResult(
            NOT_CONVERGED, spec.spec_id, stages,
            f"failed metrics: {report.failed_metrics()}"
            + (f"; missing diagnostics: {report.missing_diagnostics}"
               if report.missing_diagnostics else ""),
            {"validation": report.to_dict()}, rolled_back=True))

    @staticmethod
    def _rollback(target: Dict[str, Any], snapshot: Dict[str, Any]) -> None:
        target.clear()
        target.update(copy.deepcopy(snapshot))
