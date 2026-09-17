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
from blender_core.reconstruction.verification.runner import generate_diagnostic_renders
from blender_core.reconstruction.perception.board_extractor import (
    create_concept_drawing_board,
    extract_panels_from_board,
    parse_drawing_sheet_with_ocr,
    cross_check_callout_against_pixels,
    check_tesseract_available,
    CalloutContract,
    PerceptionConflictError,
    UnsupportedVisualFeatureDetected
)
from blender_core.reconstruction.perception.spec_generator import (
    generate_specification_from_evidence,
    EvidenceInterpretationError
)
from blender_core.reconstruction.validator.preflight import validate_spec, PreflightError

OUTPUT_BASE = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "scratch", "test_input_boundary"))

class ImageInputBoundaryAndRejectionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        os.makedirs(OUTPUT_BASE, exist_ok=True)
        cls.tess_avail, cls.tess_ver = check_tesseract_available()
        cls.report = {
            "title": "Input Boundary, OCR Perception, and Layered Rejection Report",
            "tesseract_environment": {
                "available": cls.tess_avail,
                "version": cls.tess_ver
            },
            "input_boundary_audit": {
                "panel_regions": "Detected from sheet borders and view headers in image pixels",
                "view_identity": "Detected from textual headers ('VIEW: FRONT', etc.) in image pixels",
                "dimension_callouts": "Parsed via Tesseract OCR token boxes and confidence scores",
                "geometric_association": "Callouts mapped to nearest panel by spatial centroid proximity (< 150 px)",
                "pixel_cross_check": "Callout mm values verified against panel silhouette pixel extents",
                "physical_scale": "Derived from callout mm / silhouette pixel ratio (not inherited from camera)",
                "target_held_out_dimensions": "Strictly absent from image pixels, annotations, filenames, and metadata",
                "wall_floor_thickness": "Explicitly declared as assumed shell family policy; never claimed as ground truth"
            },
            "cases": {}
        }

        # Step 0: Render a reference solid to generate clean panel views for board synthesis
        gt_spec = ReconstructionSpec(
            spec_id="boundary_ref_75x65x45",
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
        gt_dir = os.path.join(OUTPUT_BASE, "ref_model")
        solid = build_geometry(gt_spec)
        artifacts = export_results(solid, gt_dir, "ref_model")
        cls.renders = generate_diagnostic_renders(artifacts["stl"], gt_dir, gt_spec)

    @classmethod
    def tearDownClass(cls):
        report_path = os.path.join(OUTPUT_BASE, "boundary_rejection_report.json")
        with open(report_path, "w") as f:
            json.dump(cls.report, f, indent=2)

    def test_01_tesseract_ocr_token_parsing_with_confidence(self):
        """
        Verify that Tesseract parses dimension callouts from image pixels,
        extracts token bounding boxes, and records confidence >= 70%.
        """
        if not self.tess_avail:
            self.skipTest(f"Tesseract binary missing: {self.tess_ver}")

        # Neutral filename: drawing_sheet_alpha.png (no dimension leakage)
        sheet_path = os.path.join(OUTPUT_BASE, "drawing_sheet_alpha.png")
        panel_imgs = {v: self.renders[v]["path"] for v in ["front", "top", "right"]}

        callouts = [
            {"text": "WIDTH: 75.0 mm", "pos": (120, 1050), "line": [(80, 1045), (560, 1045)]},
            {"text": "HEIGHT: 45.0 mm", "pos": (1140, 750), "line": [(1130, 560), (1130, 1040)]}
        ]

        crops = create_concept_drawing_board(
            panel_images=panel_imgs,
            output_path=sheet_path,
            dimension_callouts=callouts,
            title="DWG: ALPHA SPEC CONTAINER"
        )

        # Parse directly from image pixels using OCR
        ocr_result = parse_drawing_sheet_with_ocr(sheet_path, panel_regions=crops)

        extracted = ocr_result["extracted_callouts"]
        self.assertIn("overall_width", extracted)
        self.assertIn("overall_height", extracted)

        w_callout = extracted["overall_width"]
        h_callout = extracted["overall_height"]

        self.assertEqual(w_callout["value"], 75.0)
        self.assertEqual(h_callout["value"], 45.0)
        self.assertGreaterEqual(w_callout["confidence"], CalloutContract.MIN_CONFIDENCE_THRESHOLD)
        self.assertGreaterEqual(h_callout["confidence"], CalloutContract.MIN_CONFIDENCE_THRESHOLD)
        self.assertEqual(w_callout["classification"], "measured")
        self.assertTrue(w_callout["is_authoritative"])

        # Check geometric association: width callout should be associated with panel_front
        self.assertEqual(w_callout["associated_panel"], "front")

        self.__class__.report["cases"]["ocr_parsing_alpha"] = {
            "test_layer": "perception",
            "status": "PASS",
            "extracted_callouts": {
                k: {"value": v["value"], "conf": v["confidence"], "panel": v["associated_panel"]}
                for k, v in extracted.items()
            }
        }

    def test_02_pixel_cross_check_consistency_and_conflict_detection(self):
        """
        Verify cross-check between OCR callout value (mm) and panel silhouette extent (px).
        Consistent dimensions pass; fabricated/erroneous callouts fail cleanly.
        """
        panels_dir = os.path.join(OUTPUT_BASE, "cross_check_panels")
        front_crop = self.renders["front"]["path"]

        # 1. Consistent callout: 75.0 mm at 120mm scale / 512px -> passes
        res_pass = cross_check_callout_against_pixels(
            panel_crop_path=front_crop,
            callout_value=75.0,
            dimension_axis="width",
            camera_scale=120.0,
            tolerance_pct=0.15
        )
        self.assertEqual(res_pass["status"], "PASS")
        self.assertLess(res_pass["discrepancy_pct"], 10.0)

        # 2. Fabricated / erroneous callout: 120.0 mm (+60% error) -> triggers PerceptionConflictError
        with self.assertRaises(PerceptionConflictError) as cm:
            cross_check_callout_against_pixels(
                panel_crop_path=front_crop,
                callout_value=120.0,
                dimension_axis="width",
                camera_scale=120.0,
                tolerance_pct=0.15
            )
        self.assertIn("cross-check failed", str(cm.exception).lower())

        self.__class__.report["cases"]["pixel_cross_check"] = {
            "test_layer": "perception",
            "status": "PASS",
            "consistent_check": res_pass,
            "inconsistent_rejection": str(cm.exception)
        }

    def test_03_rearranged_board_layout_independence(self):
        """
        Verify that perception handles rearranged board layouts (custom grid positions).
        Proves extraction is not tied to a single rigid panel coordinate grid.
        """
        if not self.tess_avail:
            self.skipTest("Tesseract missing")

        sheet_path = os.path.join(OUTPUT_BASE, "drawing_sheet_rearranged.png")
        panel_imgs = {v: self.renders[v]["path"] for v in ["front", "top", "right"]}

        # Rearranged layout: Front at top-right, Top at bottom-left, Right at bottom-right
        custom_layout = {
            "front": (800, 80, 480, 480),
            "top": (80, 560, 480, 480),
            "right": (800, 560, 480, 480)
        }

        callouts = [
            {"text": "WIDTH: 75.0 mm", "pos": (850, 50), "line": [(800, 75), (1280, 75)]},
            {"text": "HEIGHT: 45.0 mm", "pos": (1300, 250), "line": [(1290, 80), (1290, 560)]}
        ]

        crops = create_concept_drawing_board(
            panel_images=panel_imgs,
            output_path=sheet_path,
            layout=custom_layout,
            dimension_callouts=callouts,
            title="DWG: REARRANGED LAYOUT VARIANT"
        )

        ocr_result = parse_drawing_sheet_with_ocr(sheet_path, panel_regions=crops)
        extracted = ocr_result["extracted_callouts"]

        self.assertIn("overall_width", extracted)
        self.assertIn("overall_height", extracted)
        self.assertEqual(extracted["overall_width"]["value"], 75.0)
        # Verify geometric association mapped to the relocated front panel (at x=800, y=80)
        self.assertEqual(extracted["overall_width"]["associated_panel"], "front")

        self.__class__.report["cases"]["rearranged_layout"] = {
            "test_layer": "perception",
            "status": "PASS",
            "layout_coordinates": custom_layout,
            "associated_callouts": {
                k: {"val": v["value"], "panel": v["associated_panel"], "dist_px": v["distance_to_panel_px"]}
                for k, v in extracted.items()
            }
        }

    def test_04_perception_layer_conflicting_callouts_rejection(self):
        """
        PERCEPTION LAYER: When drawing sheet image pixels contain conflicting callouts
        (e.g. WIDTH: 75.0 and WIDTH: 95.0), the OCR perception parser catches the contradiction
        and declines before specification generation.
        """
        if not self.tess_avail:
            self.skipTest("Tesseract missing")

        sheet_path = os.path.join(OUTPUT_BASE, "drawing_sheet_conflicting_pixels.png")
        panel_imgs = {v: self.renders[v]["path"] for v in ["front", "top", "right"]}

        callouts = [
            {"text": "WIDTH: 75.0 mm", "pos": (120, 1050)},
            {"text": "WIDTH: 95.0 mm", "pos": (200, 50)}
        ]

        crops = create_concept_drawing_board(
            panel_images=panel_imgs,
            output_path=sheet_path,
            dimension_callouts=callouts,
            title="DWG: CONFLICTING CALLOUTS TEST"
        )

        with self.assertRaises(PerceptionConflictError) as cm:
            parse_drawing_sheet_with_ocr(sheet_path, panel_regions=crops)

        self.assertIn("conflicting dimension callouts", str(cm.exception).lower())

        self.__class__.report["cases"]["perception_conflicting_callouts"] = {
            "test_layer": "perception",
            "status": "PASS (DECLINED_AT_PERCEPTION)",
            "caught_reason": str(cm.exception)
        }

    def test_05_downstream_semantic_conflicting_callouts_rejection(self):
        """
        SEMANTIC LAYER: When downstream specification generator receives conflicting dimension records,
        it declines to invent geometry. Labeled distinctly as semantic validation.
        """
        extracted_mock = {
            "front": {"path": self.renders["front"]["path"], "confidence": 0.95, "crop_rect": [80, 560, 480, 480]}
        }
        conflicts = [
            {"entity": "overall_width", "val1": 75.0, "val2": 95.0, "source": "Disagreement across views"}
        ]

        with self.assertRaises(EvidenceInterpretationError) as cm:
            generate_specification_from_evidence(
                spec_id="semantic_conflict_spec",
                extracted_panels=extracted_mock,
                dimension_callouts={"overall_width": 75.0},
                inferred_dimensions={"overall_length": 60.0},
                conflicts=conflicts
            )

        self.assertIn("contradictory dimensions", str(cm.exception).lower())

        self.__class__.report["cases"]["semantic_conflicting_callouts"] = {
            "test_layer": "semantic",
            "status": "PASS (DECLINED_AT_SEMANTIC_PREFLIGHT)",
            "caught_reason": str(cm.exception)
        }

    def test_06_perception_layer_unsupported_visual_feature_rejection(self):
        """
        PERCEPTION LAYER: When drawing sheet image pixels contain visual annotations
        specifying unsupported features (e.g. 'NOTE: SNAP_FIT_CLIP ON RIM'), perception parser
        declines reconstruction before CAD.
        """
        if not self.tess_avail:
            self.skipTest("Tesseract missing")

        sheet_path = os.path.join(OUTPUT_BASE, "drawing_sheet_unsupported_pixels.png")
        panel_imgs = {v: self.renders[v]["path"] for v in ["front", "top", "right"]}

        annotations = [
            {"text": "NOTE: SNAP_FIT_CLIP INTERFACE", "pos": (150, 40), "color": (200, 20, 20)}
        ]

        crops = create_concept_drawing_board(
            panel_images=panel_imgs,
            output_path=sheet_path,
            annotations=annotations,
            title="DWG: UNSUPPORTED CLIP TEST"
        )

        with self.assertRaises(UnsupportedVisualFeatureDetected) as cm:
            parse_drawing_sheet_with_ocr(sheet_path, panel_regions=crops)

        self.assertIn("unsupported features", str(cm.exception).lower())

        self.__class__.report["cases"]["perception_unsupported_features"] = {
            "test_layer": "perception",
            "status": "PASS (DECLINED_AT_PERCEPTION)",
            "caught_reason": str(cm.exception)
        }

    def test_07_downstream_semantic_unsupported_feature_rejection(self):
        """
        SEMANTIC LAYER: When specification includes unsupported feature tags directly in JSON schema,
        preflight validation declines to build. Labeled distinctly as semantic validation.
        """
        extracted_mock = {
            "front": {"path": self.renders["front"]["path"], "confidence": 0.95, "crop_rect": [80, 560, 480, 480]}
        }
        spec = generate_specification_from_evidence(
            spec_id="semantic_unsupported_spec",
            extracted_panels=extracted_mock,
            dimension_callouts={"overall_width": 75.0, "overall_height": 45.0},
            inferred_dimensions={"overall_length": 60.0},
            unsupported_features=["snap_fit_clips", "side_hinge"]
        )

        with self.assertRaises(PreflightError) as cm:
            validate_spec(spec)

        self.assertIn("unsupported features", str(cm.exception).lower())

        self.__class__.report["cases"]["semantic_unsupported_features"] = {
            "test_layer": "semantic",
            "status": "PASS (DECLINED_AT_SEMANTIC_PREFLIGHT)",
            "caught_reason": str(cm.exception)
        }

if __name__ == "__main__":
    unittest.main()
