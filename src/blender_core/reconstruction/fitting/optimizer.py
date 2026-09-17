import os
import copy
from typing import Dict, Any, List, Optional, Tuple
from scipy.optimize import minimize

from blender_core.reconstruction.models.spec import ReconstructionSpec
from blender_core.reconstruction.validator.preflight import validate_spec, PreflightError
from blender_core.reconstruction.compiler.brep_builder import build_geometry, BuildError
from blender_core.reconstruction.validator.post_build import validate_geometry, PostBuildValidationError
from blender_core.reconstruction.compiler.export import export_results
from blender_core.reconstruction.verification.runner import generate_diagnostic_renders, RenderError
from blender_core.reconstruction.verification.metrics import evaluate_view_discrepancy

class BoundedOptimizer:
    """
    Hardened bounded numerical optimizer for fitting continuous geometric parameters.
    - Strictly enforces parameter bounds and locked parameter immutability.
    - Evaluates multi-view image loss against calibrated reference panels.
    - Rejects candidates failing hard physical geometry gates (assigns penalty without corrupting best state).
    - Distinguishes relative loss improvement from true gate acceptance via acceptance_threshold.
    - Isolates evaluation caching using reference and camera contract keys.
    """
    def __init__(
        self,
        base_spec: ReconstructionSpec,
        ref_renders: Dict[str, Dict[str, Any]],
        work_dir: str,
        tunable_params: List[str],
        bounds: List[Tuple[float, float]],
        views: List[str] = ["front", "top", "right"],
        boundary_weight: float = 0.2,
        acceptance_threshold: float = 0.15,
        max_iterations: int = 15,
        is_scale_invariant: bool = False,
        isolate_shadows: bool = False
    ):
        self.base_spec = base_spec
        self.ref_renders = ref_renders
        self.work_dir = os.path.abspath(work_dir)
        self.tunable_params = tunable_params
        self.bounds = bounds
        self.views = views
        self.boundary_weight = boundary_weight
        self.acceptance_threshold = acceptance_threshold
        self.max_iterations = max_iterations
        self.is_scale_invariant = is_scale_invariant or getattr(base_spec.evidence, "is_scale_invariant", False)
        self.isolate_shadows = isolate_shadows

        os.makedirs(self.work_dir, exist_ok=True)

        if len(tunable_params) != len(bounds):
            raise ValueError(f"Number of tunable_params ({len(tunable_params)}) must match bounds ({len(bounds)})")

        # In scale_invariant mode, lock overall bounding box envelope
        if self.is_scale_invariant:
            for locked_dim in ["overall_width", "overall_length", "overall_height"]:
                if locked_dim in tunable_params:
                    raise ValueError(
                        f"In scale_invariant mode, overall envelope dimension '{locked_dim}' is locked to the "
                        "normalized proportional ratio and cannot be tuned directly as an unconstrained parameter."
                    )

        # Verify locked parameters are never in tunable_params
        for p_id, p_obj in base_spec.geometry.parameters.items():
            if not p_obj.is_editable and p_id in tunable_params:
                raise ValueError(f"Authoritative parameter '{p_id}' is locked (is_editable=False) and cannot be tuned.")

        # Cache key namespace incorporates spec ID, camera scale, and resolution
        contract = base_spec.render_contract
        self.cache_prefix = f"{base_spec.spec_id}_scale{contract.camera_scale}_res{contract.resolution[0]}"
        self.cache: Dict[str, float] = {}

        self.iteration_count = 0
        self.best_loss = float("inf")
        self.best_candidate_spec: Optional[ReconstructionSpec] = None
        self.best_metrics: Optional[Dict[str, Any]] = None
        self.history: List[Dict[str, Any]] = []

    def _set_nested_param(self, geom, param_path: str, value: float):
        """Support setting both top-level geom attributes and scaffold station values."""
        if "." in param_path:
            parts = param_path.split(".")
            if parts[0] == "scaffold" and "stations[" in parts[1]:
                idx = int(parts[1].split("[")[1].split("]")[0])
                attr = parts[2]
                st = geom.scaffold.stations[idx]
                setattr(st, attr, value)
            else:
                raise ValueError(f"Unsupported nested parameter path: {param_path}")
        elif param_path in ["top_width", "top_length", "mid_width", "mid_length", "base_width", "base_length"] and geom.scaffold:
            # Convenience alias for scaffold stations
            stations = geom.scaffold.stations
            if param_path == "base_width":
                stations[0].width = value
            elif param_path == "base_length":
                stations[0].length = value
            elif param_path == "top_width":
                stations[-1].width = value
            elif param_path == "top_length":
                stations[-1].length = value
            elif param_path == "mid_width" and len(stations) >= 3:
                stations[1].width = value
            elif param_path == "mid_length" and len(stations) >= 3:
                stations[1].length = value
            else:
                setattr(geom, param_path, value)
        else:
            if not hasattr(geom, param_path):
                raise ValueError(f"Parameter '{param_path}' not found on GeometrySpec.")
            setattr(geom, param_path, value)
            if param_path in geom.parameters:
                geom.parameters[param_path].value = value

    def _get_nested_param(self, geom, param_path: str) -> float:
        if "." in param_path:
            parts = param_path.split(".")
            if parts[0] == "scaffold" and "stations[" in parts[1]:
                idx = int(parts[1].split("[")[1].split("]")[0])
                attr = parts[2]
                return float(getattr(geom.scaffold.stations[idx], attr))
            raise ValueError(f"Unsupported nested parameter path: {param_path}")
        elif param_path in ["top_width", "top_length", "mid_width", "mid_length", "base_width", "base_length"] and geom.scaffold:
            stations = geom.scaffold.stations
            if param_path == "base_width":
                return stations[0].width
            elif param_path == "base_length":
                return stations[0].length
            elif param_path == "top_width":
                return stations[-1].width
            elif param_path == "top_length":
                return stations[-1].length
            elif param_path == "mid_width" and len(stations) >= 3:
                return stations[1].width
            elif param_path == "mid_length" and len(stations) >= 3:
                return stations[1].length
        return float(getattr(geom, param_path))

    def _param_values_to_spec(self, param_values: List[float]) -> ReconstructionSpec:
        spec = copy.deepcopy(self.base_spec)
        # Clamping to bounds to ensure strict bound adherence
        clamped_values = []
        for val, (b_low, b_high) in zip(param_values, self.bounds):
            clamped_val = max(b_low, min(b_high, float(val)))
            clamped_values.append(clamped_val)

        for name, val, (b_low, b_high) in zip(self.tunable_params, clamped_values, self.bounds):
            self._set_nested_param(spec.geometry, name, val)
            if name in spec.geometry.parameters:
                spec.geometry.parameters[name].value = val
                spec.geometry.parameters[name].bounds = (b_low, b_high)

        if spec.geometry.scaffold and spec.geometry.scaffold.stations:
            spec.geometry.overall_width = max(st.width for st in spec.geometry.scaffold.stations)
            spec.geometry.overall_length = max(st.length for st in spec.geometry.scaffold.stations)
            spec.geometry.overall_height = max(st.z_height for st in spec.geometry.scaffold.stations)
            if "overall_width" in spec.geometry.parameters:
                spec.geometry.parameters["overall_width"].value = spec.geometry.overall_width
            if "overall_length" in spec.geometry.parameters:
                spec.geometry.parameters["overall_length"].value = spec.geometry.overall_length
            if "overall_height" in spec.geometry.parameters:
                spec.geometry.parameters["overall_height"].value = spec.geometry.overall_height
        return spec

    def loss_function(self, param_values: List[float]) -> float:
        """
        Transactional loss evaluation:
        1. Clamps parameters strictly to declared bounds.
        2. Preflight semantic checks.
        3. CAD compilation.
        4. Independent physical geometry validation.
        5. Headless Blender diagnostic renders.
        6. Multi-view composite loss calculation.
        """
        self.iteration_count += 1

        # Check bounds violation penalty if optimizer requests out-of-bounds point
        out_of_bounds = False
        for val, (b_low, b_high) in zip(param_values, self.bounds):
            if val < b_low - 1e-4 or val > b_high + 1e-4:
                out_of_bounds = True
                break

        # Generate cache key
        clamped_vals = [max(b_low, min(b_high, float(v))) for v, (b_low, b_high) in zip(param_values, self.bounds)]
        cache_key = f"{self.cache_prefix}_" + "_".join(f"{v:.3f}" for v in clamped_vals)
        if cache_key in self.cache:
            return self.cache[cache_key]

        cand_id = f"opt_iter_{self.iteration_count:03d}"
        cand_dir = os.path.join(self.work_dir, cand_id)

        try:
            cand_spec = self._param_values_to_spec(clamped_vals)
            cand_spec.spec_id = cand_id

            # Gate 1: Preflight
            validate_spec(cand_spec)

            # Gate 2: CAD Build
            solid = build_geometry(cand_spec)

            # Gate 3: Physical Geometry Validator (Hard constraint)
            geom_metrics = validate_geometry(solid, cand_spec)

            # Export
            artifacts = export_results(solid, cand_dir, cand_id)

            # Render Bridge
            cand_renders = generate_diagnostic_renders(artifacts["stl"], cand_dir, cand_spec, views=self.views)

            # Evaluate multi-view discrepancies against reference
            total_loss = 0.0
            view_scores = {}
            ortho_scale = cand_spec.render_contract.camera_scale
            res = cand_spec.render_contract.resolution[0]

            for v in self.views:
                if v not in self.ref_renders:
                    continue
                ref_path = self.ref_renders[v]["path"]
                cand_path = cand_renders[v]["path"]
                disc = evaluate_view_discrepancy(
                    ref_path, cand_path, ortho_scale, res, isolate_shadows=self.isolate_shadows
                )

                iou = disc["silhouette_iou"]
                b_dist_mm = disc["boundary_distance"]["symmetric_mean_mm"] or 0.0
                v_loss = (1.0 - iou) + self.boundary_weight * b_dist_mm

                total_loss += v_loss
                view_scores[v] = {
                    "iou": iou,
                    "boundary_mm": b_dist_mm,
                    "loss": round(v_loss, 4)
                }

            if out_of_bounds:
                total_loss += 5.0 # Boundary penalty

            record = {
                "iteration": self.iteration_count,
                "params": {name: round(float(v), 3) for name, v in zip(self.tunable_params, clamped_vals)},
                "total_loss": round(total_loss, 4),
                "view_scores": view_scores,
                "gate_passed": True
            }

            if total_loss < self.best_loss and not out_of_bounds:
                self.best_loss = total_loss
                self.best_candidate_spec = cand_spec
                self.best_metrics = geom_metrics.to_dict()
                record["new_best"] = True

            self.history.append(record)
            self.cache[cache_key] = total_loss
            return total_loss

        except (PreflightError, PostBuildValidationError, RenderError, BuildError, Exception) as e:
            penalty = 1000.0 + self.iteration_count
            self.history.append({
                "iteration": self.iteration_count,
                "params": {name: round(float(v), 3) for name, v in zip(self.tunable_params, clamped_vals)},
                "total_loss": penalty,
                "gate_passed": False,
                "rejection_reason": str(e)
            })
            self.cache[cache_key] = penalty
            return penalty

    def evaluate_parameter_sensitivity_sweep(
        self,
        param_name: str,
        nominal_value: float,
        deltas: Optional[List[float]] = None
    ) -> Dict[str, Any]:
        """
        Perform a systematic 1D parameter sensitivity sweep around nominal value.
        Reports:
        - Silhouette IoU per delta
        - Symmetric Mean Boundary Distance (px and mm) per delta
        - Total composite loss per delta
        - Ambiguity interval / deadband width where loss change <= 1e-4
        - Physical pixel resolution: camera_scale / resolution_px
        """
        if deltas is None:
            deltas = [-2.0, -1.0, -0.5, -0.25, -0.1, 0.0, 0.1, 0.25, 0.5, 1.0, 2.0]

        ortho_scale = self.base_spec.render_contract.camera_scale
        res_px = self.base_spec.render_contract.resolution[0]
        pixel_size_mm = ortho_scale / res_px

        sweep_results = []
        zero_delta_loss = None

        for delta in deltas:
            eval_val = nominal_value + delta
            # Evaluate loss directly
            loss = self.loss_function([eval_val])
            # Retrieve detailed view metrics from last history record
            last_rec = self.history[-1] if self.history else {}
            v_scores = last_rec.get("view_scores", {})
            avg_iou = sum(s["iou"] for s in v_scores.values()) / max(1, len(v_scores)) if v_scores else 0.0
            avg_boundary_mm = sum(s["boundary_mm"] for s in v_scores.values()) / max(1, len(v_scores)) if v_scores else 0.0

            if delta == 0.0:
                zero_delta_loss = loss

            sweep_results.append({
                "delta_mm": round(delta, 3),
                "parameter_value": round(eval_val, 3),
                "total_loss": round(loss, 4),
                "mean_iou": round(avg_iou, 4),
                "mean_boundary_mm": round(avg_boundary_mm, 4),
                "mean_boundary_px": round(avg_boundary_mm / pixel_size_mm, 2)
            })

        # Determine deadband (interval where loss <= zero_delta_loss + 0.002 or IoU >= 0.998)
        deadband_deltas = [
            r["delta_mm"] for r in sweep_results
            if zero_delta_loss is not None and abs(r["total_loss"] - zero_delta_loss) <= 0.005
        ]
        min_deadband = min(deadband_deltas) if deadband_deltas else 0.0
        max_deadband = max(deadband_deltas) if deadband_deltas else 0.0

        return {
            "param_name": param_name,
            "nominal_value": nominal_value,
            "pixel_resolution_mm": round(pixel_size_mm, 4),
            "camera_scale": ortho_scale,
            "render_resolution": res_px,
            "deadband_interval_mm": [min_deadband, max_deadband],
            "deadband_span_mm": round(max_deadband - min_deadband, 3),
            "is_asymmetric": min_deadband != -max_deadband,
            "resolution_tolerance_claim": (
                f"Dimensions are resolvable to roughly one pixel bin (~{pixel_size_mm:.2f} mm). "
                f"Fitted values represent an empirical raster bin [{min_deadband:+.2f}, {max_deadband:+.2f}] mm; "
                f"exact sub-pixel position within the bin is unrecoverable from silhouette alone."
            ),
            "sweep_data": sweep_results
        }

    def fit(self, initial_values: List[float], method: str = "Nelder-Mead", max_iterations: Optional[int] = None) -> Dict[str, Any]:
        """Run bounded numerical optimization with separated geometry and visual acceptance classification."""
        max_iters = max_iterations or self.max_iterations
        if method == "Powell":
            options = {
                "maxiter": max_iters,
                "xtol": 0.5,
                "ftol": 0.01,
                "disp": False
            }
        else:
            options = {
                "maxiter": max_iters,
                "xatol": 0.5,
                "fatol": 0.01,
                "disp": False
            }

        res = minimize(
            self.loss_function,
            x0=initial_values,
            method=method,
            bounds=self.bounds,
            options=options
        )

        has_valid_candidate = (self.best_candidate_spec is not None)
        visual_pass = has_valid_candidate and (self.best_loss <= self.acceptance_threshold)
        geom_pass = has_valid_candidate and (self.best_metrics is not None and self.best_metrics.get("solid_is_valid", False))
        accepted = visual_pass and geom_pass

        if not has_valid_candidate:
            final_status = "failed_all_candidates_invalid"
        elif accepted:
            final_status = "accepted_scale_invariant" if self.is_scale_invariant else "accepted_against_supplied_constraints"
        elif geom_pass and not visual_pass:
            final_status = "not_converged"
        else:
            final_status = "not_converged"

        best_params_dict = None
        if self.best_candidate_spec:
            best_params_dict = {
                name: self._get_nested_param(self.best_candidate_spec.geometry, name)
                for name in self.tunable_params
            }

        return {
            "status": final_status,
            "accepted": accepted,
            "best_loss": round(self.best_loss, 4) if has_valid_candidate else None,
            "geometry_acceptance": {
                "status": "PASS" if geom_pass else "FAIL",
                "solid_valid": self.best_metrics.get("solid_is_valid", False) if self.best_metrics else False,
                "cavity_detected": self.best_metrics.get("cavity_detected", False) if self.best_metrics else False,
                "top_opening_verified": self.best_metrics.get("top_opening_verified", False) if self.best_metrics else False
            },
            "visual_acceptance": {
                "status": "PASS" if visual_pass else "FAIL",
                "best_loss": round(self.best_loss, 4) if has_valid_candidate else None,
                "threshold": self.acceptance_threshold
            },
            "best_params": best_params_dict,
            "geometry_metrics": self.best_metrics,
            "total_evaluations": self.iteration_count,
            "history": self.history,
            "best_spec": self.best_candidate_spec
        }

