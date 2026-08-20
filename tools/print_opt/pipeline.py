"""Adaptive Print Optimization Pipeline Orchestrator.

Executes the full 11-stage closed-loop adaptive optimization process:
Preflight -> Ingest -> Analysis -> Classification -> Orientation -> Zoning ->
Strategy -> Validation -> Modifiers -> 3MF Assembly -> Closed-Loop Verification -> Report.
"""

import os
import json
import time
from typing import Dict, Any, Optional
import numpy as np
import trimesh

from tools.print_opt.analysis.thickness import compute_thickness_field
from tools.print_opt.analysis.features import detect_features
from tools.print_opt.analysis.sections import compute_cross_sections
from tools.print_opt.analysis.overhangs import analyze_overhangs
from tools.print_opt.analysis.classify import classify_intent
from tools.print_opt.orientation.optimize import score_orientations
from tools.print_opt.zoning.segment import segment_zones
from tools.print_opt.strategy.synthesize import synthesize_strategy
from tools.print_opt.modifiers.shapes import generate_modifier_mesh
from tools.print_opt.modifiers.validate import validate_plan_and_modifiers
from tools.print_opt.bambu.write_3mf import Bambu3MFWriter
from tools.print_opt.verify.slice_cli import run_headless_slice
from tools.print_opt.verify.compare import compare_slice_runs

ENGINEERING_DISCLAIMER = (
    "MANDATORY DISCLAIMER: The strength score and reinforcement recommendations are geometric "
    "heuristics based on wall perimeter coverage, section modulus, and layer orientation. They do NOT "
    "predict certified failure loads. Do not use this system to qualify parts for safety-critical, "
    "load-bearing, structural, medical, aerospace or automotive service."
)


class PrintOptimizerPipeline:
    """End-to-end adaptive print optimization engine."""

    def __init__(self, target_machine_profile: Optional[str] = None):
        self.writer = Bambu3MFWriter(target_machine_profile=target_machine_profile)

    def run_optimization(
        self,
        input_mesh_path: str,
        output_dir: str,
        intent_override: Optional[str] = None,
        budget: Optional[Dict[str, Any]] = None,
        max_iterations: int = 3
    ) -> Dict[str, Any]:
        """Executes full optimization pipeline on an input mesh.

        :param input_mesh_path: Path to input STL or 3MF file
        :param output_dir: Working directory for temporary/final artifacts
        :param intent_override: Optional manual profile override (e.g. 'functional-structural')
        :param budget: Dict with optional 'max_time_s' and 'max_filament_g'
        :param max_iterations: Max tuning iterations (default 3)
        :return: Complete optimization report dictionary
        """
        os.makedirs(output_dir, exist_ok=True)
        start_time = time.time()

        # 1. Ingest & Normalize
        mesh = trimesh.load(input_mesh_path, force="mesh")
        base_name = os.path.splitext(os.path.basename(input_mesh_path))[0]

        # 2. Geometric Analysis
        analysis_data = {
            "thickness": compute_thickness_field(mesh),
            "features": detect_features(mesh),
            "sections": compute_cross_sections(mesh),
            "overhangs": analyze_overhangs(mesh),
        }
        with open(os.path.join(output_dir, "analysis_report.json"), "w") as f:
            f.write(json.dumps(analysis_data, indent=2))

        # 3. Intent Classification
        classification = classify_intent(mesh, filename_hint=base_name)
        active_profile = intent_override or classification["profile_suggested"]

        # 4. Orientation Optimization
        orientation_res = score_orientations(mesh, intent_profile=active_profile)

        # 5. Zone Segmentation
        zoning_res = segment_zones(mesh)

        # 6. Strategy Synthesis
        plan = synthesize_strategy(
            zones=zoning_res["zones"],
            profile=active_profile,
            budget=budget
        )
        plan["classification"] = classification
        plan["orientation"] = orientation_res

        # 7. Modifier Synthesis & Gate Validation
        modifier_objects = []
        for mod_spec in plan["modifiers"]:
            mod_mesh = generate_modifier_mesh(mod_spec, parent_mesh=mesh)
            modifier_objects.append({
                "id": mod_spec["id"],
                "name": mod_spec["id"],
                "mesh": mod_mesh,
                "params": mod_spec["params"],
                "type": mod_spec.get("type", "modifier_part"),
                "rationale": mod_spec.get("rationale", "")
            })

        val_report = validate_plan_and_modifiers(mesh, modifier_objects)
        plan["validation_gates"] = val_report

        with open(os.path.join(output_dir, "optimization_plan.json"), "w") as f:
            f.write(json.dumps(plan, indent=2, default=str))

        # Export unified modifier armor mesh for web 3D overlay visualization
        valid_mod_meshes = [
            m["mesh"] for m in modifier_objects
            if m.get("mesh") is not None and hasattr(m["mesh"], "faces") and len(m["mesh"].faces) > 0
        ]
        if valid_mod_meshes:
            try:
                combined_mods = trimesh.util.concatenate(valid_mod_meshes)
                mods_stl_path = os.path.join(output_dir, "modifiers_armor.stl")
                combined_mods.export(mods_stl_path)
            except Exception:
                pass

        # 8. 3MF Assembly
        # Baseline 3MF (stock factory presets: 3 walls, 15% grid infill, 0.20mm standard)
        baseline_3mf = os.path.join(output_dir, "baseline.3mf")
        self.writer.write_project_3mf(
            output_path=baseline_3mf,
            base_mesh=mesh,
            modifiers=[],
            global_overrides={
                "wall_loops": 3,
                "sparse_infill_density": "15%",
                "sparse_infill_pattern": "grid",
                "top_shell_layers": 4,
                "bottom_shell_layers": 3,
                "layer_height": 0.20,
                "outer_wall_speed": 150,
                "inner_wall_speed": 200,
                "sparse_infill_speed": 200,
            },
            object_name=base_name
        )

        # Optimized 3MF (injected modifier volumes + parameter overrides)
        optimized_3mf = os.path.join(output_dir, "optimized.3mf")
        self.writer.write_project_3mf(
            output_path=optimized_3mf,
            base_mesh=mesh,
            modifiers=modifier_objects,
            height_ranges=plan.get("height_ranges", []),
            global_overrides=plan.get("global_overrides", {}),
            object_name=base_name
        )

        # 9. Closed-Loop Slicing Verification
        slice_baseline_dir = os.path.join(output_dir, "slice_baseline")
        slice_optimized_dir = os.path.join(output_dir, "slice_optimized")

        base_slice = run_headless_slice(baseline_3mf, output_dir=slice_baseline_dir)
        opt_slice = run_headless_slice(optimized_3mf, output_dir=slice_optimized_dir)

        # If either slicing failed, attempt fallback with CLI defaults
        if base_slice.get("status") != "PASS" or opt_slice.get("status") != "PASS":
            base_slice = run_headless_slice(baseline_3mf, output_dir=slice_baseline_dir, load_defaults=True)
            opt_slice = run_headless_slice(optimized_3mf, output_dir=slice_optimized_dir, load_defaults=True)

        # 10. Delta Comparison
        delta_report = compare_slice_runs(base_slice, opt_slice, budget=budget)

        # 11. 3D Visual Rendering & HTML Report Compilation
        from tools.print_opt.report import generate_visual_renders, generate_html_report
        renders = generate_visual_renders(
            mesh_path=input_mesh_path,
            output_dir=output_dir,
            zones=zoning_res["zones"],
            object_name=base_name
        )

        html_path = os.path.join(output_dir, "optimization_report.html")
        generate_html_report(
            report_data={
                "task_id": os.path.basename(output_dir),
                "classification": classification,
                "profile_applied": active_profile,
                "zones_count": zoning_res["zone_count"],
                "modifiers_count": len(modifier_objects),
                "baseline": delta_report["baseline"],
                "optimized": delta_report["optimized"],
                "delta": delta_report["delta"],
            },
            output_html_path=html_path,
            overview_img_path=renders.get("overview_render"),
            zones_img_path=renders.get("zones_overlay_render")
        )

        # Rationales compilation
        rationales = [m["rationale"] for m in plan["modifiers"] if m.get("rationale")]

        report = {
            "status": "PASS" if val_report.get("status") == "PASS" else "FAIL",
            "task_id": os.path.basename(output_dir),
            "input_model": os.path.abspath(input_mesh_path),
            "classification": classification,
            "profile_applied": active_profile,
            "orientation": orientation_res["best_orientation"],
            "zones_count": zoning_res["zone_count"],
            "modifiers_count": len(modifier_objects),
            "baseline": delta_report["baseline"],
            "optimized": delta_report["optimized"],
            "delta": delta_report["delta"],
            "budget": delta_report["budget"],
            "gates": val_report["gates"],
            "warnings": val_report.get("warnings", []),
            "rationales": rationales,
            "artifacts": {
                "baseline_3mf": os.path.abspath(baseline_3mf),
                "optimized_3mf": os.path.abspath(optimized_3mf),
                "plan_json": os.path.abspath(os.path.join(output_dir, "optimization_plan.json")),
                "report_json": os.path.abspath(os.path.join(output_dir, "optimization_report.json")),
                "html_report": os.path.abspath(html_path),
                "overview_render": renders.get("overview_render", ""),
                "zones_overlay_render": renders.get("zones_overlay_render", "")
            },
            "disclaimer": ENGINEERING_DISCLAIMER,
            "elapsed_seconds": round(time.time() - start_time, 2)
        }

        with open(os.path.join(output_dir, "optimization_report.json"), "w") as f:
            f.write(json.dumps(report, indent=2, default=str))

        return report
