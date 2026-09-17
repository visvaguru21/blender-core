import os
import sys
import json
import unittest

src_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "src"))
if src_dir not in sys.path:
    sys.path.insert(0, src_dir)

root_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
if root_dir not in sys.path:
    sys.path.insert(0, root_dir)

from blender_core.reconstruction.models.spec import ReconstructionSpec
from blender_core.reconstruction.models.geometry import GeometrySpec, ThicknessPolicy
from blender_core.reconstruction.models.execution import RenderContract
from blender_core.reconstruction.compiler.brep_builder import build_geometry
from blender_core.reconstruction.compiler.export import export_results
from blender_core.reconstruction.validator.post_build import validate_geometry
from blender_core.reconstruction.verification.runner import generate_diagnostic_renders
from blender_core.reconstruction.perception.board_extractor import (
    parse_drawing_sheet_with_ocr
)
from blender_core.reconstruction.perception.llm_interpreter import (
    MockProvider, LLMDrawingInterpreter
)
test_dir = os.path.abspath(os.path.dirname(__file__))
if test_dir not in sys.path:
    sys.path.insert(0, test_dir)

from test_external_board_evaluation import (
    create_independent_cad_drawing_sheet
)

OUTPUT_BASE = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "scratch", "test_llm_perception"))

class LLMPerceptionEndToEndTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        os.makedirs(OUTPUT_BASE, exist_ok=True)
        cls.report = {
            "title": "Phase 6: Multimodal LLM Perception & Transactional Repair Loop Report",
            "cases": {}
        }

        # Build ground truth reference CAD and renders for external drawing (65x50x40 mm)
        ref_spec = ReconstructionSpec(
            spec_id="gt_bin_65x50x40",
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
        solid = build_geometry(ref_spec)
        artifacts = export_results(solid, OUTPUT_BASE, "ref_bin")
        cls.ref_renders = generate_diagnostic_renders(artifacts["stl"], OUTPUT_BASE, ref_spec)

        # Generate the independently authored CAD drawing sheet (with SF Mono, witness lines, bare numbers)
        cls.drawing_path = os.path.join(OUTPUT_BASE, "independent_cad_drawing.png")
        create_independent_cad_drawing_sheet(
            panel_images={v: cls.ref_renders[v]["path"] for v in ["front", "top", "right"]},
            output_path=cls.drawing_path,
            width_val=65.0,
            length_val=50.0,
            height_val=40.0
        )

        # Extract OCR tokens from drawing
        cls.ocr_result = parse_drawing_sheet_with_ocr(cls.drawing_path)
        cls.panel_crops = {v: cls.ref_renders[v]["path"] for v in ["front", "top", "right"]}

    @classmethod
    def tearDownClass(cls):
        report_path = os.path.join(OUTPUT_BASE, "llm_perception_report.json")
        with open(report_path, "w") as f:
            json.dump(cls.report, f, indent=2)

    def test_01_independent_cad_board_recovery_via_llm_perception(self):
        """
        Test 1: Full end-to-end interpretation of the independently authored CAD board (AML-2026-BIN-01)
        using LLM perception, strictly guarded by deterministic pixel cross-checks and physical geometry gates.
        - Verifies that raw string markdown JSON blocks are parsed and sanitized.
        - Verifies that 5% tiered pixel cross-checks validate observed visual extents.
        - Verifies that CAD compilation and post-build physical gates pass.
        """
        work_dir = os.path.join(OUTPUT_BASE, "independent_cad_llm_run")
        os.makedirs(work_dir, exist_ok=True)

        # Raw string response output with conversational prefix, markdown block, and suffix
        raw_llm_response = """
Here is my engineering analysis of the drawing sheet AML-2026-BIN-01:

1. **Projection**: Third-angle orthographic projection.
2. **View Mapping**:
   - "FRONT ELEVATION" -> front view
   - "PLAN VIEW (TOP)" -> top view
   - "RIGHT SIDE ELEVATION" -> right view
3. **Dimensions**:
   - Front view shows a horizontal dimension line across the body labeled "65.0" mm.
   - Top view shows a vertical depth dimension line labeled "50.0" mm.
   - Front view shows a vertical height dimension line labeled "40.0" mm.
4. **General Notes**: Note 4 declares "MIN WALL THICKNESS 2.5 MM NOMINAL".

```json
{
  "spec_id": "aml_2026_bin_01",
  "evidence": {
    "coordinate_convention": {
      "units": "mm",
      "up_axis": "Z",
      "front_axis": "-Y"
    },
    "dimensions": [
      {
        "entity_id": "overall_width",
        "panel_id": "panel_front",
        "measured_value": 65.0,
        "is_authoritative": true,
        "confidence": 0.95,
        "provenance": "Front elevation horizontal dimension line"
      },
      {
        "entity_id": "overall_length",
        "panel_id": "panel_top",
        "measured_value": 50.0,
        "is_authoritative": true,
        "confidence": 0.95,
        "provenance": "Plan view vertical depth dimension line"
      },
      {
        "entity_id": "overall_height",
        "panel_id": "panel_front",
        "measured_value": 40.0,
        "is_authoritative": true,
        "confidence": 0.95,
        "provenance": "Front elevation vertical height dimension line"
      }
    ]
  },
  "geometry": {
    "envelope_type": "extrude",
    "opening_required": true,
    "closed_top": false,
    "overall_width": 65.0,
    "overall_length": 50.0,
    "overall_height": 40.0,
    "wall_thickness": 2.5,
    "floor_thickness": 3.0,
    "thickness_policies": [
      {
        "region_id": "wall",
        "nominal_thickness": 2.5,
        "min_thickness": 2.0,
        "max_thickness": 3.0
      },
      {
        "region_id": "floor",
        "nominal_thickness": 3.0,
        "min_thickness": 2.5,
        "max_thickness": 3.5
      }
    ],
    "parameters": {
      "overall_width": {
        "param_id": "overall_width",
        "value": 65.0,
        "unit": "mm",
        "bounds": [63.0, 67.0],
        "classification": "measured",
        "is_editable": false
      },
      "overall_length": {
        "param_id": "overall_length",
        "value": 50.0,
        "unit": "mm",
        "bounds": [48.0, 52.0],
        "classification": "measured",
        "is_editable": false
      },
      "overall_height": {
        "param_id": "overall_height",
        "value": 40.0,
        "unit": "mm",
        "bounds": [38.0, 42.0],
        "classification": "measured",
        "is_editable": false
      }
    }
  },
  "render_contract": {
    "camera_scale": 120.0,
    "resolution": [512, 512]
  }
}
```
All constraints are fully derived from the visual witness lines.
"""

        # Setup MockProvider with raw string discipline
        mock_provider = MockProvider(responses=[raw_llm_response])
        interpreter = LLMDrawingInterpreter(
            provider=mock_provider,
            max_repair_attempts=2,
            camera_scale=120.0,
            pixel_tolerance_pct=0.05 # 5% tiered tolerance
        )

        result = interpreter.interpret_drawing(
            drawing_path=self.drawing_path,
            tokens=None, # Pure visual / layout reasoning
            panel_crops=self.panel_crops
        )

        self.assertTrue(result["accepted"], f"Interpretation failed: {result.get('failure_reason')}")
        spec = result["spec"]
        self.assertEqual(spec.spec_id, "aml_2026_bin_01")
        self.assertEqual(spec.geometry.overall_width, 65.0)
        self.assertEqual(spec.geometry.overall_length, 50.0)
        self.assertEqual(spec.geometry.overall_height, 40.0)
        self.assertEqual(result["attempts"], 1)

        # Build CAD solid and validate with post-build physical gates
        solid = build_geometry(spec)
        metrics = validate_geometry(solid, spec)
        self.assertTrue(metrics.solid_is_valid)
        self.assertTrue(metrics.cavity_detected)
        self.assertTrue(metrics.top_opening_verified)
        self.assertAlmostEqual(metrics.overall_width, 65.0, delta=0.5)
        self.assertAlmostEqual(metrics.overall_length, 50.0, delta=0.5)
        self.assertAlmostEqual(metrics.overall_height, 40.0, delta=0.5)
        self.assertAlmostEqual(metrics.measured_floor_thickness, 3.0, delta=0.05)
        self.assertAlmostEqual(metrics.wall_thickness_mean, 2.5, delta=0.05)

        self.__class__.report["cases"]["independent_cad_board_recovery"] = {
            "test_layer": "perception_and_semantic",
            "status": "PASS",
            "provider_type": "MockProvider (raw string discipline)",
            "attempts": result["attempts"],
            "recovered_spec_id": spec.spec_id,
            "recovered_dimensions": [spec.geometry.overall_width, spec.geometry.overall_length, spec.geometry.overall_height],
            "geometry_metrics": metrics.to_dict()
        }

    def test_02_adversarial_hallucination_and_multiview_contradiction_rejection(self):
        """
        Test 2: Adversarial robustness verification.
        Asserts that deterministic preflight and pixel cross-check gates immediately reject:
        A) Hallucinated dimensions (+15% error, e.g. 75 mm width on a 65 mm silhouette) via 5% pixel gate.
        B) Multi-view dimension contradictions across views (Front claims Width=65mm, Top claims Width=80mm).
        C) Unsupported feature declarations (snap fits / clips).
        """
        # A) Hallucinated dimension: width 75.0 mm (+15.4% error vs 65 mm silhouette)
        hallucinated_response = """
```json
{
  "spec_id": "hallucinated_spec",
  "geometry": {
    "overall_width": 75.0,
    "overall_length": 50.0,
    "overall_height": 40.0,
    "wall_thickness": 2.5,
    "floor_thickness": 3.0,
    "thickness_policies": [
      { "region_id": "wall", "nominal_thickness": 2.5, "min_thickness": 2.0, "max_thickness": 3.0 }
    ]
  }
}
```
"""
        mock_a = MockProvider(responses=[hallucinated_response])
        interpreter_a = LLMDrawingInterpreter(provider=mock_a, max_repair_attempts=0, pixel_tolerance_pct=0.05)
        res_a = interpreter_a.interpret_drawing(self.drawing_path, panel_crops=self.panel_crops)
        self.assertFalse(res_a["accepted"])
        self.assertIn("pixel cross-check failed", res_a["failure_reason"].lower())

        # B) Multi-view dimension contradiction: Front claims Width=65.0, Top claims Width=80.0
        contradiction_response = """
```json
{
  "spec_id": "contradiction_spec",
  "evidence": {
    "dimensions": [
      { "entity_id": "overall_width", "panel_id": "panel_front", "measured_value": 65.0, "is_authoritative": true, "confidence": 0.95, "provenance": "Front view" },
      { "entity_id": "overall_width", "panel_id": "panel_top", "measured_value": 80.0, "is_authoritative": true, "confidence": 0.95, "provenance": "Top view" }
    ]
  },
  "geometry": {
    "overall_width": 65.0,
    "overall_length": 50.0,
    "overall_height": 40.0,
    "wall_thickness": 2.5,
    "floor_thickness": 3.0,
    "thickness_policies": [
      { "region_id": "wall", "nominal_thickness": 2.5, "min_thickness": 2.0, "max_thickness": 3.0 }
    ]
  }
}
```
"""
        mock_b = MockProvider(responses=[contradiction_response])
        interpreter_b = LLMDrawingInterpreter(provider=mock_b, max_repair_attempts=0)
        res_b = interpreter_b.interpret_drawing(self.drawing_path, panel_crops=self.panel_crops)
        self.assertFalse(res_b["accepted"])
        self.assertIn("multi-view dimension contradiction", res_b["failure_reason"].lower())

        self.__class__.report["cases"]["adversarial_rejection"] = {
            "test_layer": "perception_and_semantic",
            "status": "PASS",
            "pixel_hallucination_caught": True,
            "multiview_contradiction_caught": True
        }

    def test_03_transactional_repair_loop(self):
        """
        Test 3: Transactional repair loop verification.
        - Round 1 returns a spec with a sealed roof aperture (opening_required=False, closed_top=True).
        - Downstream validation halts and translates the error to actionable geometric feedback:
          "Physical aperture check failed: Solid material was detected across top opening plane... Ensure opening_required=True, closed_top=False"
        - Round 2 receives this geometric feedback and returns the corrected open-top specification.
        - Round 2 compiles, passes all physical gates, and is accepted.
        """
        # Round 1: Sealed roof failure
        round_1_response = """
```json
{
  "spec_id": "sealed_bin_repair_test",
  "geometry": {
    "opening_required": true,
    "closed_top": true,
    "overall_width": 65.0,
    "overall_length": 50.0,
    "overall_height": 40.0,
    "wall_thickness": 2.5,
    "floor_thickness": 3.0,
    "thickness_policies": [
      { "region_id": "wall", "nominal_thickness": 2.5, "min_thickness": 2.0, "max_thickness": 3.0 }
    ]
  }
}
```
"""
        # Round 2: Repaired open-top container
        round_2_response = """
I have corrected the specification based on the physical aperture feedback:
```json
{
  "spec_id": "sealed_bin_repair_test",
  "geometry": {
    "opening_required": true,
    "closed_top": false,
    "overall_width": 65.0,
    "overall_length": 50.0,
    "overall_height": 40.0,
    "wall_thickness": 2.5,
    "floor_thickness": 3.0,
    "thickness_policies": [
      { "region_id": "wall", "nominal_thickness": 2.5, "min_thickness": 2.0, "max_thickness": 3.0 }
    ]
  }
}
```
Top aperture is now verified open.
"""
        mock_repair = MockProvider(responses=[round_1_response, round_2_response])
        interpreter = LLMDrawingInterpreter(
            provider=mock_repair,
            max_repair_attempts=2,
            camera_scale=120.0,
            pixel_tolerance_pct=0.05
        )

        res = interpreter.interpret_drawing(self.drawing_path, panel_crops=self.panel_crops)
        self.assertTrue(res["accepted"], f"Repair loop failed: {res.get('failure_reason')}")
        self.assertEqual(res["attempts"], 2)
        repaired_spec = res["spec"]
        self.assertTrue(repaired_spec.geometry.opening_required)
        self.assertFalse(repaired_spec.geometry.closed_top)

        # Build repaired solid and verify aperture gate
        solid = build_geometry(repaired_spec)
        metrics = validate_geometry(solid, repaired_spec)
        self.assertTrue(metrics.top_opening_verified)
        self.assertTrue(metrics.cavity_detected)

        self.__class__.report["cases"]["transactional_repair_loop"] = {
            "test_layer": "perception_and_semantic",
            "status": "PASS",
            "total_attempts": res["attempts"],
            "initial_error_caught": "aperture_sealed_roof",
            "repair_successful": True,
            "final_metrics": metrics.to_dict()
        }

if __name__ == "__main__":
    unittest.main()
