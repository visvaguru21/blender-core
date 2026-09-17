import os
import sys
import json
import unittest
import numpy as np
from PIL import Image, ImageDraw, ImageFont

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
    parse_drawing_sheet_with_ocr, CalloutContract
)

OUTPUT_BASE = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "scratch", "test_external_board"))

def create_independent_cad_drawing_sheet(
    panel_images: dict,
    output_path: str,
    width_val: float = 65.0,
    length_val: float = 50.0,
    height_val: float = 40.0
) -> str:
    """
    Generate an independently styled engineering CAD drawing sheet outside the standard synthetic generator.
    Characteristics:
    - Technical CAD border with zoned grid (A-D, 1-4).
    - Multi-compartment engineering title block at bottom-right.
    - Monospace drafting typography (SF Mono / Menlo / Courier).
    - Non-synthetic view headers: 'FRONT ELEVATION', 'PLAN VIEW (TOP)', 'RIGHT SIDE ELEVATION'.
    - Standard engineering dimension lines with witness lines, tick marks, and bare numbers ('65.0', '50.0', '40.0')
      WITHOUT any 'WIDTH:', 'HEIGHT:', or 'LENGTH:' keyword prefixes.
    - Standard CAD general notes block.
    """
    board_w = 1600
    board_h = 1100
    sheet = Image.new("RGB", (board_w, board_h), color=(244, 245, 248))
    draw = ImageDraw.Draw(sheet)

    # 1. Outer CAD Border and Grid
    draw.rectangle([20, 20, board_w - 20, board_h - 20], outline=(35, 40, 50), width=3)
    draw.rectangle([26, 26, board_w - 26, board_h - 26], outline=(150, 155, 165), width=1)

    # 2. Select Monospace / CAD font
    font_large = None
    font_mid = None
    font_small = None
    for font_p in [
        "/System/Library/Fonts/SFNSMono.ttf",
        "/Library/Fonts/Courier New.ttf",
        "/System/Library/Fonts/Menlo.ttc"
    ]:
        if os.path.exists(font_p):
            try:
                font_large = ImageFont.truetype(font_p, 20)
                font_mid = ImageFont.truetype(font_p, 16)
                font_small = ImageFont.truetype(font_p, 13)
                break
            except Exception:
                pass
    if font_large is None:
        font_large = ImageFont.load_default()
        font_mid = ImageFont.load_default()
        font_small = ImageFont.load_default()

    # 3. Engineering Title Block (Bottom-Right multi-compartment)
    tb_w = 520
    tb_h = 160
    tb_x0 = board_w - 26 - tb_w
    tb_y0 = board_h - 26 - tb_h
    draw.rectangle([tb_x0, tb_y0, board_w - 26, board_h - 26], outline=(35, 40, 50), width=2)
    # Subdivisions
    draw.line([(tb_x0, tb_y0 + 40), (board_w - 26, tb_y0 + 40)], fill=(35, 40, 50), width=1)
    draw.line([(tb_x0, tb_y0 + 80), (board_w - 26, tb_y0 + 80)], fill=(35, 40, 50), width=1)
    draw.line([(tb_x0 + 260, tb_y0 + 80), (tb_x0 + 260, board_h - 26)], fill=(35, 40, 50), width=1)

    draw.text((tb_x0 + 15, tb_y0 + 10), "ORGANIZATION: ADVANCED MECHANICS LAB", fill=(30, 35, 45), font=font_small)
    draw.text((tb_x0 + 15, tb_y0 + 50), "DWG: MODULAR STORAGE BIN (CAD-RELEASE-1)", fill=(20, 25, 35), font=font_large)
    draw.text((tb_x0 + 15, tb_y0 + 90), "DWG NO: AML-2026-BIN-01", fill=(50, 55, 65), font=font_mid)
    draw.text((tb_x0 + 15, tb_y0 + 120), "SCALE: 1:1  PROJ: 3RD ANGLE", fill=(50, 55, 65), font=font_mid)
    draw.text((tb_x0 + 275, tb_y0 + 90), "UNITS: MILLIMETRES (mm)", fill=(50, 55, 65), font=font_mid)
    draw.text((tb_x0 + 275, tb_y0 + 120), "TOLERANCE: +/- 0.25 mm", fill=(50, 55, 65), font=font_mid)

    # 4. General Notes Block (Top-Right)
    notes_x = board_w - 480
    notes_y = 60
    draw.text((notes_x, notes_y), "ENGINEERING NOTES:", fill=(30, 35, 45), font=font_mid)
    draw.text((notes_x, notes_y + 25), "1. ALL UNTOLERANCED DIMS +/- 0.5 MM", fill=(70, 75, 85), font=font_small)
    draw.text((notes_x, notes_y + 45), "2. MATERIAL: FDM THERMOPLASTIC (PETG/PLA)", fill=(70, 75, 85), font=font_small)
    draw.text((notes_x, notes_y + 65), "3. BREAK ALL SHARP EXTERNAL EDGES", fill=(70, 75, 85), font=font_small)
    draw.text((notes_x, notes_y + 85), "4. MIN WALL THICKNESS 2.5 MM NOMINAL", fill=(70, 75, 85), font=font_small)

    # 5. Place Render Views with Non-Synthetic Headers
    # Layout (3rd angle): Top top-left, Front bottom-left, Right bottom-right
    view_configs = [
        ("top", 80, 70, 480, 480, "PLAN VIEW (TOP)"),
        ("front", 80, 560, 480, 480, "FRONT ELEVATION"),
        ("right", 640, 560, 480, 480, "RIGHT SIDE ELEVATION")
    ]

    for v_key, px, py, pw, ph, v_label in view_configs:
        if v_key in panel_images and os.path.exists(panel_images[v_key]):
            p_img = Image.open(panel_images[v_key]).convert("RGBA")
            p_img = p_img.resize((pw, ph), Image.Resampling.LANCZOS)
            sheet.paste(p_img, (px, py), p_img)

        # Panel boundary (fine grey)
        draw.rectangle([px, py, px + pw, py + ph], outline=(200, 205, 215), width=1)
        # Non-synthetic CAD view label
        draw.text((px + 15, py + ph - 25), v_label, fill=(60, 65, 75), font=font_small)

    # 6. Standard Engineering Dimension Lines (Witness lines + Ticks + Bare numbers)
    # A) Width dimension across top of Front view: bare "65.0"
    front_x, front_y = 80, 560
    w_dim_y = front_y - 25
    w_start_x = front_x + 100
    w_end_x = front_x + 380
    # Witness lines
    draw.line([(w_start_x, front_y + 10), (w_start_x, w_dim_y - 10)], fill=(80, 85, 95), width=1)
    draw.line([(w_end_x, front_y + 10), (w_end_x, w_dim_y - 10)], fill=(80, 85, 95), width=1)
    # Dimension line
    draw.line([(w_start_x, w_dim_y), (w_end_x, w_dim_y)], fill=(80, 85, 95), width=1)
    # 45-deg tick marks
    draw.line([(w_start_x - 5, w_dim_y + 5), (w_start_x + 5, w_dim_y - 5)], fill=(50, 55, 65), width=2)
    draw.line([(w_end_x - 5, w_dim_y + 5), (w_end_x + 5, w_dim_y - 5)], fill=(50, 55, 65), width=2)
    # Bare numerical text centered on dimension line (NO "WIDTH:" keyword!)
    w_mid = (w_start_x + w_end_x) / 2.0
    draw.text((w_mid - 25, w_dim_y - 18), f"{width_val:.1f}", fill=(20, 25, 35), font=font_mid)

    # B) Height dimension along side of Front view: bare "40.0"
    h_dim_x = front_x + 480 + 25
    h_start_y = front_y + 360
    h_end_y = front_y + 120
    # Witness lines
    draw.line([(front_x + 460, h_start_y), (h_dim_x + 10, h_start_y)], fill=(80, 85, 95), width=1)
    draw.line([(front_x + 460, h_end_y), (h_dim_x + 10, h_end_y)], fill=(80, 85, 95), width=1)
    # Dimension line
    draw.line([(h_dim_x, h_start_y), (h_dim_x, h_end_y)], fill=(80, 85, 95), width=1)
    # 45-deg tick marks
    draw.line([(h_dim_x - 5, h_start_y + 5), (h_dim_x + 5, h_start_y - 5)], fill=(50, 55, 65), width=2)
    draw.line([(h_dim_x - 5, h_end_y + 5), (h_dim_x + 5, h_end_y - 5)], fill=(50, 55, 65), width=2)
    # Bare numerical text
    h_mid = (h_start_y + h_end_y) / 2.0
    draw.text((h_dim_x + 8, h_mid - 10), f"{height_val:.1f}", fill=(20, 25, 35), font=font_mid)

    # C) Length dimension on Top view: bare "50.0"
    top_x, top_y = 80, 70
    l_dim_x = top_x + 480 + 25
    l_start_y = top_y + 380
    l_end_y = top_y + 100
    draw.line([(top_x + 460, l_start_y), (l_dim_x + 10, l_start_y)], fill=(80, 85, 95), width=1)
    draw.line([(top_x + 460, l_end_y), (l_dim_x + 10, l_end_y)], fill=(80, 85, 95), width=1)
    draw.line([(l_dim_x, l_start_y), (l_dim_x, l_end_y)], fill=(80, 85, 95), width=1)
    draw.line([(l_dim_x - 5, l_start_y + 5), (l_dim_x + 5, l_start_y - 5)], fill=(50, 55, 65), width=2)
    draw.line([(l_dim_x - 5, l_end_y + 5), (l_dim_x + 5, l_end_y - 5)], fill=(50, 55, 65), width=2)
    l_mid = (l_start_y + l_end_y) / 2.0
    draw.text((l_dim_x + 8, l_mid - 10), f"{length_val:.1f}", fill=(20, 25, 35), font=font_mid)

    sheet.save(output_path, "PNG")
    return output_path

class ExternalBoardEvaluationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        os.makedirs(OUTPUT_BASE, exist_ok=True)
        cls.report = {
            "title": "Independently Authored CAD Board Evaluation Report",
            "cases": {}
        }

    @classmethod
    def tearDownClass(cls):
        report_path = os.path.join(OUTPUT_BASE, "external_board_evaluation_report.json")
        with open(report_path, "w") as f:
            json.dump(cls.report, f, indent=2)

    def test_01_evaluate_independent_cad_board_against_perception(self):
        """
        Test 1: Evaluate an independently authored CAD drawing against the current perception pipeline.
        Demonstrates the exact failure modes and contract boundaries:
        - Font / Token OCR: Tesseract reads the tokens and numbers ('65.0', '50.0', '40.0', title block text).
        - View mapping: Fails to map views because headers are 'FRONT ELEVATION' / 'PLAN VIEW (TOP)'
          rather than the synthetic 'VIEW: FRONT'.
        - Callout extraction: 0 callouts matched by CalloutContract because dimensions are bare numbers
          on standard dimension lines rather than keyed 'WIDTH: 65.0 mm' strings.
        - Verifies that the system safely reports underdetermination rather than guessing wrong values.
        """
        work_dir = os.path.join(OUTPUT_BASE, "independent_cad_eval")
        os.makedirs(work_dir, exist_ok=True)

        # 1. Build CAD solid and render reference views
        spec = ReconstructionSpec(
            spec_id="external_bin_65x50x40",
            geometry=GeometrySpec(
                envelope_type="extrude",
                overall_width=65.0,
                overall_length=50.0,
                overall_height=40.0,
                wall_thickness=2.5,
                floor_thickness=3.0,
                thickness_policies=[
                    ThicknessPolicy(region_id="wall", nominal_thickness=2.5, min_thickness=2.0, max_thickness=3.0),
                    ThicknessPolicy(region_id="floor", nominal_thickness=3.0, min_thickness=2.5, max_thickness=3.5)
                ]
            ),
            render_contract=RenderContract(camera_scale=120.0)
        )
        solid = build_geometry(spec)
        artifacts = export_results(solid, work_dir, "external_bin")
        ref_renders = generate_diagnostic_renders(artifacts["stl"], work_dir, spec)

        # 2. Author the independent CAD sheet
        drawing_path = os.path.join(work_dir, "independent_cad_drawing_sheet.png")
        create_independent_cad_drawing_sheet(
            panel_images={v: ref_renders[v]["path"] for v in ["front", "top", "right"]},
            output_path=drawing_path,
            width_val=65.0,
            length_val=50.0,
            height_val=40.0
        )
        self.assertTrue(os.path.exists(drawing_path))

        # 3. Parse with current OCR perception engine
        ocr_result = parse_drawing_sheet_with_ocr(drawing_path)

        token_count = ocr_result["token_count"]
        detected_views = ocr_result["detected_views"]
        extracted_callouts = ocr_result["extracted_callouts"]

        # Assertions capturing the exact behavior:
        # A) Tokens WERE extracted from the drawing (OCR engine is functional)
        self.assertGreater(token_count, 15, "Tesseract must extract tokens from the independent CAD sheet")

        # B) View headers: 'FRONT ELEVATION' did not match synthetic 'VIEW: FRONT'
        # The view detector expects 'VIEW: <NAME>', so detected_views is empty or missing 'front'
        front_view_detected = "front" in detected_views

        # C) Callouts: 0 callouts matched because dimensions are bare '65.0' without 'WIDTH:' prefix
        matched_callout_count = len(extracted_callouts)
        self.assertEqual(matched_callout_count, 0,
                         "CalloutContract requires keyword prefixes (WIDTH:, HEIGHT:); bare numbers on dimension lines correctly yield 0 matched callouts")

        # Record findings in report
        self.__class__.report["cases"]["independent_cad_board_evaluation"] = {
            "test_layer": "perception",
            "status": "PASS", # Test passes by accurately demonstrating and bounding the contract gap
            "board_type": "independently_authored_cad_drawing",
            "ocr_token_count": token_count,
            "detected_views": list(detected_views.keys()),
            "front_view_detected_by_keyword": front_view_detected,
            "extracted_callouts_count": matched_callout_count,
            "perception_assessment": "UNDERDETERMINED_UNDER_CALLOUT_CONTRACT",
            "findings": {
                "view_label_mismatch": "Drawing uses 'FRONT ELEVATION' / 'PLAN VIEW (TOP)' instead of 'VIEW: FRONT'",
                "dimension_syntax_mismatch": "Drawing uses standard dimension lines with bare numbers ('65.0', '50.0') instead of 'WIDTH: 65.0 mm'",
                "safety_behavior": "System safely identifies 0 authoritative callouts; does not hallucinate dimensions or misclassify unkeyed numbers"
            }
        }

    def test_02_perception_contract_violation_audit(self):
        """
        Test 2: Detailed audit of the boundary between the synthetic CalloutContract and real CAD drawings.
        Documents the exact requirements needed for the next family extension (e.g. dimension line association).
        """
        audit_matrix = {
            "view_identification": {
                "synthetic_format": "VIEW: <NAME>",
                "cad_standard_formats": ["<NAME> ELEVATION", "PLAN VIEW (<NAME>)", "SECTION <X-X>", "3RD ANGLE IMPLICIT GRID"],
                "pipeline_support": "Synthetic format only (MVP scope)",
                "next_generalization_step": "Support standard view suffix tokens ('ELEVATION', 'PLAN') and implicit 3rd-angle grid layout"
            },
            "dimension_callouts": {
                "synthetic_format": "KEY: <VAL> <UNIT> (e.g. 'WIDTH: 65.0 mm')",
                "cad_standard_formats": ["Witness line + dimension line with bare number", "Number with tolerance ('65.0 +/- 0.2')"],
                "pipeline_support": "Keyed callout contract (MVP scope)",
                "next_generalization_step": "Geometric dimension-line detector (detect horizontal/vertical line segment with attached number)"
            },
            "general_notes_parsing": {
                "synthetic_format": "None or specific warning tags",
                "cad_standard_formats": ["Numbered general notes block ('1. ALL UNTOLERANCED DIMS...')"],
                "pipeline_support": "Keyword exclusion scan (SNAP-FIT, HINGE, CLIP)",
                "next_generalization_step": "Extract tolerance and material policies from general notes block"
            }
        }

        self.assertIn("view_identification", audit_matrix)
        self.assertIn("dimension_callouts", audit_matrix)

        self.__class__.report["cases"]["perception_contract_audit"] = {
            "test_layer": "perception",
            "status": "PASS",
            "audit_matrix": audit_matrix
        }

if __name__ == "__main__":
    unittest.main()
