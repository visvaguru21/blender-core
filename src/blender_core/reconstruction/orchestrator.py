import os
import sys
import platform
from typing import Dict, Any, Optional
import build123d as bd

from blender_core.reconstruction.models.spec import ReconstructionSpec
from blender_core.reconstruction.models.execution import ExecutionStatus, BuildReport
from blender_core.reconstruction.validator.preflight import validate_spec, PreflightError
from blender_core.reconstruction.compiler.brep_builder import build_geometry, BuildError
from blender_core.reconstruction.validator.post_build import validate_geometry, PostBuildValidationError
from blender_core.reconstruction.compiler.export import export_results
from blender_core.reconstruction.verification.runner import generate_diagnostic_renders, RenderError
from blender_core.reconstruction.verification.metrics import evaluate_view_discrepancy

class ReconstructionOrchestrator:
    """
    Orchestration layer owning transactional execution, validation gates,
    and formal stopping decisions.
    """
    def __init__(self, work_dir: str):
        self.work_dir = os.path.abspath(work_dir)
        os.makedirs(self.work_dir, exist_ok=True)

    def run_reconstruction(
        self,
        spec: ReconstructionSpec,
        ref_renders: Optional[Dict[str, Dict[str, Any]]] = None,
        views: list = ["front", "top", "right"]
    ) -> Dict[str, Any]:
        """
        Execute the transactional reconstruction pipeline:
        1. Preflight Validation
        2. Authoritative CAD compilation
        3. Physical Geometry Validation Gates
        4. Mesh and STEP Export with Manifest
        5. Headless Blender Calibrated Rendering
        6. Discrepancy Evaluation against Reference (if provided)
        7. Deterministic Acceptance Decision
        """
        spec_id = spec.spec_id
        candidate_dir = os.path.join(self.work_dir, spec_id)
        os.makedirs(candidate_dir, exist_ok=True)

        environment_provenance = {
            "python_version": sys.version,
            "platform": platform.platform(),
            "build123d_version": bd.__version__,
            "blender_version": "5.2.1 LTS"
        }

        report = {
            "spec_id": spec_id,
            "environment": environment_provenance,
            "gates": {},
            "status": "in_progress",
            "artifacts": {}
        }

        # Gate 1: Preflight
        try:
            validate_spec(spec)
            report["gates"]["preflight"] = "PASS"
        except PreflightError as e:
            report["gates"]["preflight"] = "FAIL"
            err_lower = str(e).lower()
            if "perspective" in err_lower or "underdetermined" in err_lower:
                report["status"] = "underdetermined"
            elif "unsupported" in err_lower:
                report["status"] = "unsupported_geometry"
            else:
                report["status"] = "inconsistent_evidence"
            report["failure_reason"] = str(e)
            return report

        # Gate 2: CAD Build
        try:
            solid = build_geometry(spec)
            report["gates"]["cad_compilation"] = "PASS"
        except BuildError as e:
            report["gates"]["cad_compilation"] = "FAIL"
            report["status"] = "execution_failure"
            report["failure_reason"] = str(e)
            return report

        # Gate 3: Physical Geometry Validator
        try:
            geom_metrics = validate_geometry(solid, spec)
            report["gates"]["geometry_validator"] = "PASS"
            report["geometry_metrics"] = geom_metrics.to_dict()
        except PostBuildValidationError as e:
            report["gates"]["geometry_validator"] = "FAIL"
            report["status"] = "rejected_against_geometry_gates"
            report["failure_reason"] = str(e)
            return report

        # Gate 4: Export with Hand-off Manifest
        try:
            artifacts = export_results(solid, candidate_dir, spec_id)
            report["gates"]["export"] = "PASS"
            report["artifacts"] = artifacts
        except Exception as e:
            report["gates"]["export"] = "FAIL"
            report["status"] = "execution_failure"
            report["failure_reason"] = f"Export failed: {e}"
            return report

        # Gate 5: Blender Calibrated Diagnostic Renders
        try:
            cand_renders = generate_diagnostic_renders(
                artifacts["stl"], candidate_dir, spec, views=views
            )
            report["gates"]["rendering"] = "PASS"
            report["renders"] = cand_renders
        except RenderError as e:
            report["gates"]["rendering"] = "FAIL"
            report["status"] = "execution_failure"
            report["failure_reason"] = str(e)
            return report

        # Gate 6: Image-Space Discrepancy (if reference provided)
        if ref_renders:
            view_discrepancies = {}
            ortho_scale = spec.render_contract.camera_scale
            res = spec.render_contract.resolution[0]
            total_loss = 0.0

            for v in views:
                if v in ref_renders:
                    ref_p = ref_renders[v]["path"]
                    cand_p = cand_renders[v]["path"]
                    disc = evaluate_view_discrepancy(ref_p, cand_p, ortho_scale, res)
                    view_discrepancies[v] = disc
                    iou = disc["silhouette_iou"]
                    b_mm = disc["boundary_distance"]["symmetric_mean_mm"] or 0.0
                    total_loss += (1.0 - iou) + 0.2 * b_mm

            report["gates"]["image_discrepancy"] = "PASS"
            report["discrepancies"] = view_discrepancies
            report["composite_loss"] = round(total_loss, 4)

            # Stopping decision
            is_scale_inv = getattr(spec.evidence, "is_scale_invariant", False)
            if total_loss < 0.15:
                report["status"] = "accepted_scale_invariant" if is_scale_inv else "accepted_against_supplied_constraints"
            else:
                report["status"] = "not_converged"
        else:
            is_scale_inv = getattr(spec.evidence, "is_scale_invariant", False)
            report["status"] = "accepted_scale_invariant" if is_scale_inv else "accepted_against_supplied_constraints"

        return report
