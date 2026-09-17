"""
Phase 10: Real Concept Boards (Shading, Perspective, and Uncertainty) Test Suite
Tests:
1. Clean Orthographic Render (Scale-Invariant Recovery)
2. Perspective Distortion Rejection
3. Shadow & Highlight Adversarial (severing cast ground shadow)
4. Transitive Ratio Inconsistency Rejection
"""

import os
import sys
import json
import unittest
import numpy as np
from PIL import Image, ImageDraw

from blender_core.reconstruction.models.spec import ReconstructionSpec
from blender_core.reconstruction.models.geometry import (
    GeometrySpec, SectionalScaffold, SectionStation, ThicknessPolicy, Parameter
)
from blender_core.reconstruction.models.execution import RenderContract
from blender_core.reconstruction.models.evidence import (
    EvidenceLedger, ProportionalRatio
)
from blender_core.reconstruction.compiler.brep_builder import build_geometry
from blender_core.reconstruction.validator.post_build import validate_geometry
from blender_core.reconstruction.compiler.export import export_results
from blender_core.reconstruction.verification.runner import generate_diagnostic_renders
from blender_core.reconstruction.perception.board_extractor import (
    compute_scale_invariant_camera_scale,
    extract_foreground_mask_isolating_shadows
)
from blender_core.reconstruction.perception.llm_interpreter import (
    MockProvider, LLMDrawingInterpreter
)
from blender_core.reconstruction.fitting.optimizer import BoundedOptimizer
from blender_core.reconstruction.validator.preflight import validate_spec, PreflightError

OUTPUT_BASE = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "scratch", "test_concept_board"))

class ConceptBoardGeneralizationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        os.makedirs(OUTPUT_BASE, exist_ok=True)
        cls.report = {
            "title": "Phase 10: Real Concept Boards Generalization Report",
            "cases": {}
        }

        # 1. Establish Ground Truth Model: Tapered container
        # Base: 60 x 48 mm, Top: 45 x 36 mm, Height: 36 mm (Ratios: W:L = 1.25, W:H = 1.667, L:H = 1.333)
        cls.gt_spec = ReconstructionSpec(
            spec_id="gt_concept_tapered_container",
            geometry=GeometrySpec(
                envelope_type="loft",
                overall_width=60.0,
                overall_length=48.0,
                overall_height=36.0,
                wall_thickness=2.5,
                floor_thickness=3.0,
                scaffold=SectionalScaffold(stations=[
                    SectionStation(station_id="base", z_height=0.0, width=60.0, length=48.0, corner_radius=0.0),
                    SectionStation(station_id="top", z_height=36.0, width=45.0, length=36.0, corner_radius=0.0)
                ]),
                thickness_policies=[
                    ThicknessPolicy(region_id="wall", nominal_thickness=2.5, min_thickness=2.0, max_thickness=3.0),
                    ThicknessPolicy(region_id="floor", nominal_thickness=3.0, min_thickness=2.5, max_thickness=3.5)
                ]
            ),
            render_contract=RenderContract(camera_scale=100.0, resolution=[512, 512])
        )

        solid = build_geometry(cls.gt_spec)
        artifacts = export_results(solid, OUTPUT_BASE, "gt_concept")
        cls.gt_renders = generate_diagnostic_renders(artifacts["stl"], OUTPUT_BASE, cls.gt_spec)

    @classmethod
    def tearDownClass(cls):
        report_path = os.path.join(OUTPUT_BASE, "concept_board_report.json")
        with open(report_path, "w") as f:
            json.dump(cls.report, f, indent=2)

    def test_01_clean_orthographic_render_scale_invariant_recovery(self):
        """
        Test 1: Clean un-dimensioned shaded concept render scale-invariant recovery.
        - LLM perception extracts relative aspect ratios (W:L:H = 1.0 : 0.8 : 0.6).
        - Auto-scales camera anchor: maximum physical dimension (100 mm) pegged to reference pixel span.
        - Locks envelope (100, 80, 60 mm) to prevent ratio leakage; tunes internal station taper.
        - Status reaches 'accepted_scale_invariant'.
        - Aspect ratios match ground truth within pixel resolution deadband.
        """
        work_dir = os.path.join(OUTPUT_BASE, "scale_invariant_run")
        os.makedirs(work_dir, exist_ok=True)

        # 1. Proportional Spec proposed by LLM (Normalized baseline: Width = 100 mm, Length = 80 mm, Height = 60 mm)
        # GT ratios: W/L = 60/48 = 1.25 (i.e. L/W = 0.8), W/H = 60/36 = 1.667 (i.e. H/W = 0.6)
        # Taper ratio in GT: Top width = 45 mm (45/60 = 0.75 of base), Top length = 36 mm (36/48 = 0.75 of base)
        # Initial guess for top width: 90 mm (0.9 of base; incorrect taper)
        cand_spec = ReconstructionSpec(
            spec_id="scale_invariant_candidate",
            evidence=EvidenceLedger(
                is_scale_invariant=True,
                proportional_ratios=[
                    ProportionalRatio(ratio_id="width_to_length", primary_axis="width", reference_axis="length", ratio_value=1.25, confidence=0.95),
                    ProportionalRatio(ratio_id="width_to_height", primary_axis="width", reference_axis="height", ratio_value=1.6667, confidence=0.95),
                    ProportionalRatio(ratio_id="length_to_height", primary_axis="length", reference_axis="height", ratio_value=1.3333, confidence=0.95)
                ]
            ),
            geometry=GeometrySpec(
                envelope_type="loft",
                overall_width=100.0,
                overall_length=80.0,
                overall_height=60.0,
                wall_thickness=2.5,
                floor_thickness=3.0,
                scaffold=SectionalScaffold(stations=[
                    SectionStation(station_id="base", z_height=0.0, width=100.0, length=80.0),
                    SectionStation(station_id="top", z_height=60.0, width=90.0, length=72.0) # perturbed initial guess
                ]),
                parameters={
                    "overall_width": Parameter(param_id="overall_width", value=100.0, unit="mm", is_editable=False),
                    "overall_length": Parameter(param_id="overall_length", value=80.0, unit="mm", is_editable=False),
                    "overall_height": Parameter(param_id="overall_height", value=60.0, unit="mm", is_editable=False),
                    "top_width": Parameter(param_id="top_width", value=90.0, unit="mm", bounds=(50.0, 100.0), is_editable=True)
                },
                thickness_policies=[
                    ThicknessPolicy(region_id="wall", nominal_thickness=2.5, min_thickness=2.0, max_thickness=3.0),
                    ThicknessPolicy(region_id="floor", nominal_thickness=3.0, min_thickness=2.5, max_thickness=3.5)
                ]
            ),
            render_contract=RenderContract(camera_scale=166.667, resolution=[512, 512]) # Will be dynamically calibrated
        )

        # 2. Refinement 1: Auto-scaling metric anchor
        # In GT front render (camera_scale=100.0, res=512, gt_width=60mm):
        # ref_pixel_span = 60 * 512 / 100 = 307.2 px
        # For cand_width = 100mm, calibrated camera_scale = 100 * 512 / 307.2 = 166.667 mm!
        front_ref = Image.open(self.gt_renders["front"]["path"])
        ref_mask = np.array(front_ref)[:, :, -1] > 128
        ref_pixel_width = np.sum(np.any(ref_mask, axis=0)) # ~308 px
        calibrated_scale = compute_scale_invariant_camera_scale(
            cad_max_extent_mm=100.0,
            reference_max_extent_px=float(ref_pixel_width),
            render_resolution=512
        )
        cand_spec.render_contract.camera_scale = calibrated_scale

        # 3. Refinement 2: BoundedOptimizer locks envelope W, L, H; tunes top_width
        optimizer = BoundedOptimizer(
            base_spec=cand_spec,
            ref_renders=self.gt_renders,
            work_dir=os.path.join(work_dir, "fitting"),
            tunable_params=["top_width"],
            bounds=[(60.0, 95.0)],
            views=["front"],
            acceptance_threshold=0.15,
            max_iterations=12,
            is_scale_invariant=True
        )

        initial_loss = optimizer.loss_function([90.0])
        self.assertGreater(initial_loss, 0.20, "Initial perturbed guess should produce substantial loss.")

        # Fit
        result = optimizer.fit(initial_values=[90.0])
        self.assertTrue(result["accepted"], f"Scale-invariant fit rejected: {result}")
        self.assertEqual(result["status"], "accepted_scale_invariant")

        best_top_w = result["best_params"]["top_width"]
        # Expected top_width for 100mm base with 0.75 taper = 75.0 mm
        self.assertLessEqual(abs(best_top_w - 75.0), 2.0, f"Recovered top_width {best_top_w} should be near 75.0 mm")

        # Verify envelope dimensions remained strictly locked
        final_spec = result["best_spec"]
        self.assertEqual(final_spec.geometry.overall_width, 100.0)
        self.assertEqual(final_spec.geometry.overall_length, 80.0)
        self.assertEqual(final_spec.geometry.overall_height, 60.0)

        # Verify geometric gates on recovered solid
        final_solid = build_geometry(final_spec)
        metrics = validate_geometry(final_solid, final_spec)
        self.assertTrue(metrics.solid_is_valid)
        self.assertTrue(metrics.top_opening_verified)

        self.__class__.report["cases"]["scale_invariant_recovery"] = {
            "test_layer": "fitting_and_scale_invariance",
            "status": "PASS",
            "calibrated_camera_scale": calibrated_scale,
            "fitted_top_width_mm": round(best_top_w, 2),
            "recovered_taper_ratio": round(best_top_w / 100.0, 3),
            "ground_truth_taper_ratio": 0.75,
            "final_status": result["status"]
        }

    def test_02_perspective_distortion_rejection(self):
        """
        Test 2: Perspective Distortion Rejection.
        - Concept image has strong perspective camera cues (is_orthographic=False, score=0.85).
        - Preflight halts immediately with PreflightError.
        - LLMDrawingInterpreter returns status='underdetermined' without executing CAD compilation.
        """
        # Mock LLM detecting perspective distortion
        perspective_response = """
```json
{
  "spec_id": "perspective_concept_sketch",
  "status": "underdetermined",
  "evidence": {
    "is_orthographic": false,
    "perspective_distortion_score": 0.85,
    "conflicts": [
      {
        "conflict_id": "perspective_convergence",
        "description": "3-point perspective camera detected with converging vertical and horizontal vanishing lines.",
        "involved_entities": ["projection_type"]
      }
    ]
  }
}
```
Perspective distortion prevents deterministic orthographic CAD extraction.
"""
        mock = MockProvider(responses=[perspective_response])
        interpreter = LLMDrawingInterpreter(provider=mock, max_repair_attempts=1)
        res = interpreter.interpret_drawing(self.gt_renders["front"]["path"])

        self.assertFalse(res["accepted"])
        self.assertEqual(res["status"], "underdetermined")
        self.assertIsNone(res["spec"])

        # Also verify that if an unvalidated spec with perspective slips into preflight, preflight halts
        bad_spec = ReconstructionSpec(
            spec_id="perspective_slip_test",
            evidence=EvidenceLedger(is_orthographic=False, perspective_distortion_score=0.85),
            geometry=GeometrySpec(envelope_type="extrude", overall_width=50.0, overall_length=50.0, overall_height=50.0)
        )
        with self.assertRaises(PreflightError) as ctx:
            validate_spec(bad_spec)
        self.assertIn("Perspective projection detected", str(ctx.exception))

        self.__class__.report["cases"]["perspective_rejection"] = {
            "test_layer": "preflight_and_safety",
            "status": "PASS",
            "caught_at": "preflight_and_llm_gate",
            "status_returned": res["status"]
        }

    def test_03_shadow_and_highlight_adversarial(self):
        """
        Test 3: Shadow & Highlight Adversarial.
        - Shaded orthographic concept render has a heavy cast ground shadow extending 20 mm beyond base.
        - Naive thresholding includes shadow and stretches the bounding box.
        - extract_foreground_mask_isolating_shadows severs the shadow at the base contact.
        - Optimizer with isolate_shadows=True evaluates strictly against true geometry.
        """
        work_dir = os.path.join(OUTPUT_BASE, "shadow_adversarial")
        os.makedirs(work_dir, exist_ok=True)

        # Create a synthetic image with an object and an extended cast floor shadow
        # Background: White (255, 255, 255)
        # Object: Dark gray (60, 60, 60) centered at [156, 100] to [356, 380] (width 200, height 280)
        # Cast shadow: Light-medium gray (190, 190, 190) from Y=360 to Y=500 (touches bottom frame!)
        img = Image.new("RGBA", (512, 512), (255, 255, 255, 255))
        draw = ImageDraw.Draw(img)

        # 1. Draw cast ground shadow extending to the bottom edge
        # Floor shadow ellipse extending 40 px below the object base (Y=380 to Y=512)
        draw.ellipse([100, 360, 420, 512], fill=(190, 190, 190, 255))

        # 2. Draw solid object body
        draw.rectangle([156, 100, 356, 380], fill=(60, 60, 60, 255))

        shadow_img_path = os.path.join(work_dir, "concept_with_heavy_shadow.png")
        img.save(shadow_img_path)

        # Test Naive thresholding vs Shadow-isolating filter
        gray = np.array(img.convert("L"))
        naive_mask = gray < 240
        # Naive mask includes shadow and touches the bottom edge
        self.assertTrue(np.any(naive_mask[-5:, :]), "Naive thresholding must include the floor shadow touching bottom.")
        naive_height = np.sum(np.any(naive_mask, axis=1)) # 100 to 500 = ~400 px

        # Clean mask via extract_foreground_mask_isolating_shadows
        clean_mask = extract_foreground_mask_isolating_shadows(shadow_img_path)
        self.assertFalse(np.any(clean_mask[-3:, :]), "Shadow isolation filter must sever the ground shadow touching bottom.")
        clean_height = np.sum(np.any(clean_mask, axis=1)) # Should be ~280 px (the object height)

        # Verify true object height is isolated within 5 pixels
        self.assertLess(abs(clean_height - 280), 6, f"Clean mask height {clean_height} should match object height 280 px.")

        self.__class__.report["cases"]["shadow_isolation"] = {
            "test_layer": "perception_and_metrics",
            "status": "PASS",
            "naive_mask_height_px": int(naive_height),
            "isolated_mask_height_px": int(clean_height),
            "ground_truth_object_height_px": 280,
            "shadow_severed_successfully": True
        }

    def test_04_transitive_ratio_inconsistency_rejection(self):
        """
        Test 4: Transitive Ratio Inconsistency Rejection (Refinement 3).
        - LLM proposes mathematically impossible ratios:
          width_to_length = 2.0
          length_to_height = 2.0
          width_to_height = 2.0 (mathematically must be 4.0!)
        - Preflight detects (2.0 * 2.0 = 4.0) != 2.0 (100% discrepancy > 5% tolerance).
        - Preflight halts with PreflightError and provides actionable mathematical feedback.
        """
        bad_ratio_spec = ReconstructionSpec(
            spec_id="transitive_ratio_fail",
            evidence=EvidenceLedger(
                is_scale_invariant=True,
                proportional_ratios=[
                    ProportionalRatio(ratio_id="w_to_l", primary_axis="width", reference_axis="length", ratio_value=2.0, confidence=0.9),
                    ProportionalRatio(ratio_id="l_to_h", primary_axis="length", reference_axis="height", ratio_value=2.0, confidence=0.9),
                    ProportionalRatio(ratio_id="w_to_h", primary_axis="width", reference_axis="height", ratio_value=2.0, confidence=0.9) # Inconsistent!
                ]
            ),
            geometry=GeometrySpec(
                envelope_type="extrude",
                overall_width=100.0,
                overall_length=50.0,
                overall_height=25.0,
                wall_thickness=2.5,
                floor_thickness=3.0,
                thickness_policies=[
                    ThicknessPolicy(region_id="wall", nominal_thickness=2.5, min_thickness=2.0, max_thickness=3.0)
                ]
            )
        )

        with self.assertRaises(PreflightError) as ctx:
            validate_spec(bad_ratio_spec)

        err_msg = str(ctx.exception)
        self.assertIn("Transitive proportional ratio inconsistency", err_msg)
        self.assertIn("(width:length)=2.000 * (length:height)=2.000 = 4.000", err_msg)

        self.__class__.report["cases"]["transitive_ratio_rejection"] = {
            "test_layer": "preflight_and_math_consistency",
            "status": "PASS",
            "caught_error": err_msg
        }

if __name__ == "__main__":
    unittest.main()
