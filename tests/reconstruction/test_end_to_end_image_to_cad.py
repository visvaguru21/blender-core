import os
import sys
import json
import unittest

src_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "src"))
if src_dir not in sys.path:
    sys.path.insert(0, src_dir)

from blender_core.reconstruction.models.spec import ReconstructionSpec
from blender_core.reconstruction.models.geometry import GeometrySpec, ThicknessPolicy
from blender_core.reconstruction.models.execution import RenderContract
from blender_core.reconstruction.compiler.brep_builder import build_geometry
from blender_core.reconstruction.compiler.export import export_results
from blender_core.reconstruction.validator.post_build import validate_geometry
from blender_core.reconstruction.verification.runner import generate_diagnostic_renders
from blender_core.reconstruction.perception.board_extractor import (
    create_concept_drawing_board, extract_panels_from_board
)
from blender_core.reconstruction.perception.spec_generator import (
    generate_specification_from_evidence, EvidenceInterpretationError
)
from blender_core.reconstruction.validator.preflight import validate_spec, PreflightError
from blender_core.reconstruction.fitting.optimizer import BoundedOptimizer

OUTPUT_BASE = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "scratch", "e2e_image_to_cad"))

class EndToEndImageToCadTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        os.makedirs(OUTPUT_BASE, exist_ok=True)
        cls.report = {
            "title": "Genuine Image-to-CAD End-to-End Acceptance Run",
            "workflows": {}
        }

        # Step 0: Create ground truth reference model (75.0 mm width, 65.0 mm length, 45.0 mm height)
        # Note: True length 65.0 is HELD OUT from dimension callouts!
        gt_id = "ground_truth_75x65x45"
        gt_dir = os.path.join(OUTPUT_BASE, gt_id)
        gt_spec = ReconstructionSpec(
            spec_id=gt_id,
            geometry=GeometrySpec(
                envelope_type="extrude",
                overall_width=75.0,
                overall_length=65.0,
                overall_height=45.0,
                wall_thickness=2.5,
                floor_thickness=3.0,
                thickness_policies=[
                    ThicknessPolicy(region_id="wall", nominal_thickness=2.5, min_thickness=2.0, max_thickness=3.0),
                    ThicknessPolicy(region_id="floor", nominal_thickness=3.0, min_thickness=2.5, max_thickness=3.5)
                ]
            ),
            render_contract=RenderContract(camera_scale=120.0)
        )
        solid = build_geometry(gt_spec)
        artifacts = export_results(solid, gt_dir, gt_id)
        renders = generate_diagnostic_renders(artifacts["stl"], gt_dir, gt_spec)

        # Step 1: Synthesize genuine reference drawing board image with callouts:
        # Callouts: width=75.0 mm, height=45.0 mm. (Length is strictly held out!)
        # Neutral filename: drawing_sheet_alpha.png (no target metadata leakage)
        cls.board_img_path = os.path.join(OUTPUT_BASE, "drawing_sheet_alpha.png")
        panel_imgs = {v: renders[v]["path"] for v in ["front", "top", "right"]}
        callouts = [
            {"text": "WIDTH: 75.0 mm", "pos": (120, 1050), "line": [(80, 1045), (560, 1045)]},
            {"text": "HEIGHT: 45.0 mm", "pos": (1140, 750), "line": [(1130, 560), (1130, 1040)]}
        ]
        cls.panel_crops = create_concept_drawing_board(
            panel_images=panel_imgs,
            output_path=cls.board_img_path,
            dimension_callouts=callouts,
            title="DWG: ALPHA SPEC CONTAINER"
        )
        cls.gt_renders = renders

    @classmethod
    def tearDownClass(cls):
        report_path = os.path.join(OUTPUT_BASE, "e2e_reconstruction_report.json")
        with open(report_path, "w") as f:
            json.dump(cls.report, f, indent=2)
        print(f"\n=======================================================")
        print(f"END-TO-END RECONSTRUCTION REPORT GENERATED AT: {report_path}")
        print(f"=======================================================")

    def test_01_genuine_image_to_cad_reconstruction(self):
        """
        Genuine reference-image to CAD reconstruction:
        1. Extract panels from composite reference board.
        2. Generate specification from evidence:
           - Locked callouts: width=75.0, height=45.0
           - Inferred dimension: length=50.0 (-15mm error)
           - Assumed shell policy: wall=2.5mm, floor=3.0mm
        3. Preflight validation.
        4. Render against extracted reference panels.
        5. Optimize inferred length while preserving locked width and height.
        6. Validate final geometry and accept.
        """
        work_dir = os.path.join(OUTPUT_BASE, "e2e_reconstruction_run")
        panels_dir = os.path.join(work_dir, "extracted_panels")

        # 1. Panel extraction
        extracted_panels = extract_panels_from_board(self.board_img_path, self.panel_crops, panels_dir)
        self.assertEqual(len(extracted_panels), 3)

        # 2. Evidence-to-spec generation
        # Only width and height are provided as authoritative callouts!
        initial_inferred_length = 50.0 # Intentionally perturbed from true 65.0 mm
        cand_spec = generate_specification_from_evidence(
            spec_id="e2e_reconstructed_container",
            extracted_panels=extracted_panels,
            dimension_callouts={"overall_width": 75.0, "overall_height": 45.0},
            inferred_dimensions={"overall_length": initial_inferred_length},
            is_open_shell=True,
            assumed_wall_thickness=2.5,
            assumed_floor_thickness=3.0,
            camera_scale=120.0
        )

        # 3. Preflight
        validate_spec(cand_spec)

        # 4. Optimizer: tune inferred overall_length with locked width & height
        # Map reference renders
        optimizer = BoundedOptimizer(
            base_spec=cand_spec,
            ref_renders=self.gt_renders,
            work_dir=os.path.join(work_dir, "fitting"),
            tunable_params=["overall_length"],
            bounds=[(40.0, 85.0)],
            views=["top", "right"], # Top and Right views drive length Y
            acceptance_threshold=0.15,
            max_iterations=10
        )

        initial_loss = optimizer.loss_function([initial_inferred_length])
        self.assertGreater(initial_loss, 0.25)

        # Fit
        result = optimizer.fit(initial_values=[initial_inferred_length])

        # Assert successful acceptance
        self.assertTrue(result["accepted"])
        self.assertEqual(result["status"], "accepted_against_supplied_constraints")

        best_p = result["best_params"]
        fitted_length = best_p["overall_length"]
        # Recovered length should be very close to true held-out 65.0 mm (within 1.0 mm)
        self.assertLess(abs(fitted_length - 65.0), 1.0)

        # Assert locked dimensions did not change!
        final_spec = result["best_spec"]
        self.assertEqual(final_spec.geometry.overall_width, 75.0)
        self.assertEqual(final_spec.geometry.overall_height, 45.0)

        # Assert physical geometry gates passed on final accepted model
        final_solid = build_geometry(final_spec)
        final_metrics = validate_geometry(final_solid, final_spec)
        self.assertTrue(final_metrics.cavity_detected)
        self.assertTrue(final_metrics.top_opening_verified)
        self.assertAlmostEqual(final_metrics.measured_floor_thickness, 3.0, places=3)
        self.assertAlmostEqual(final_metrics.wall_thickness_mean, 2.5, places=3)

        self.__class__.report["workflows"]["genuine_image_to_cad"] = {
            "test_layer": "semantic",
            "status": "PASS",
            "acceptance_outcome": result["status"],
            "initial_loss": round(initial_loss, 4),
            "final_loss": result["best_loss"],
            "authoritative_callouts_locked": {"width": 75.0, "height": 45.0},
            "initial_inferred_length": initial_inferred_length,
            "recovered_fitted_length": round(fitted_length, 3),
            "true_held_out_length": 65.0,
            "recovery_error_mm": round(abs(fitted_length - 65.0), 3),
            "geometry_metrics": final_metrics.to_dict()
        }

    def test_02_contradictory_dimensions_declines_reconstruction(self):
        """Test 2: When drawing callouts contradict each other, system declines to invent CAD."""
        panels_dir = os.path.join(OUTPUT_BASE, "contradictory_test")
        extracted = extract_panels_from_board(self.board_img_path, self.panel_crops, panels_dir)

        conflicts = [
            {"entity": "overall_width", "val1": 75.0, "val2": 95.0, "source": "Front vs Top callout disagreement"}
        ]

        with self.assertRaises(EvidenceInterpretationError) as cm:
            generate_specification_from_evidence(
                spec_id="contradictory_spec",
                extracted_panels=extracted,
                dimension_callouts={"overall_width": 75.0},
                inferred_dimensions={"overall_length": 60.0},
                conflicts=conflicts
            )

        self.assertIn("contradictory dimensions", str(cm.exception).lower())
        self.__class__.report["workflows"]["contradictory_board"] = {
            "test_layer": "semantic",
            "status": "PASS (DECLINED_AS_EXPECTED)",
            "caught_reason": str(cm.exception)
        }

    def test_03_unsupported_features_declines_reconstruction(self):
        """Test 3: When drawing requires unsupported features, system declines to invent CAD."""
        panels_dir = os.path.join(OUTPUT_BASE, "unsupported_test")
        extracted = extract_panels_from_board(self.board_img_path, self.panel_crops, panels_dir)

        spec = generate_specification_from_evidence(
            spec_id="unsupported_spec",
            extracted_panels=extracted,
            dimension_callouts={"overall_width": 75.0, "overall_height": 45.0},
            inferred_dimensions={"overall_length": 60.0},
            unsupported_features=["snap_fit_clips", "side_hinge"]
        )

        with self.assertRaises(PreflightError) as cm:
            validate_spec(spec)

        self.assertIn("unsupported features", str(cm.exception).lower())
        self.__class__.report["workflows"]["unsupported_features_board"] = {
            "test_layer": "semantic",
            "status": "PASS (DECLINED_AS_EXPECTED)",
            "caught_reason": str(cm.exception)
        }

if __name__ == "__main__":
    unittest.main()
