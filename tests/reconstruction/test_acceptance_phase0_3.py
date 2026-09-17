import os
import sys
import json
import unittest
import platform
import shutil
import build123d as bd

# Ensure src is on python path
src_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "src"))
if src_dir not in sys.path:
    sys.path.insert(0, src_dir)

from blender_core.reconstruction.models.spec import ReconstructionSpec
from blender_core.reconstruction.models.geometry import (
    GeometrySpec, SectionalScaffold, SectionStation, ThicknessPolicy
)
from blender_core.reconstruction.models.execution import RenderContract
from blender_core.reconstruction.validator.preflight import validate_spec, PreflightError
from blender_core.reconstruction.compiler.brep_builder import build_geometry
from blender_core.reconstruction.validator.post_build import validate_geometry, PostBuildValidationError
from blender_core.reconstruction.compiler.export import export_results
from blender_core.reconstruction.verification.runner import generate_diagnostic_renders, RenderError

OUTPUT_BASE = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "scratch", "acceptance_run"))

class Phase0to3AcceptanceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        os.makedirs(OUTPUT_BASE, exist_ok=True)
        cls.report = {
            "title": "Phase 0-3 Acceptance Test Run",
            "environment": {
                "python_version": sys.version,
                "platform": platform.platform(),
                "build123d_version": bd.__version__,
                "blender_version": "5.2.1 LTS"
            },
            "fixtures": {}
        }

    @classmethod
    def tearDownClass(cls):
        report_path = os.path.join(OUTPUT_BASE, "acceptance_report_phase0_3.json")
        with open(report_path, "w") as f:
            json.dump(cls.report, f, indent=2)
        print(f"\n=======================================================")
        print(f"ACCEPTANCE REPORT GENERATED AT: {report_path}")
        print(f"=======================================================")

    def test_01_simple_open_top_container(self):
        """Fixture 1: Basic construction, cavity, floor, export, and calibrated renders."""
        spec_id = "fixture1_simple_container"
        out_dir = os.path.join(OUTPUT_BASE, spec_id)

        spec = ReconstructionSpec(
            spec_id=spec_id,
            geometry=GeometrySpec(
                envelope_type="extrude",
                overall_width=80.0,
                overall_length=60.0,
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

        # 1. Preflight
        validate_spec(spec)

        # 2. Build BREP
        solid = build_geometry(spec)
        self.assertTrue(solid.is_valid)

        # 3. Post-build validation
        metrics = validate_geometry(solid, spec, tolerance=1.0)
        self.assertEqual(metrics.body_count, 1)
        self.assertTrue(metrics.cavity_detected)
        self.assertTrue(metrics.top_opening_verified)
        self.assertAlmostEqual(metrics.measured_floor_thickness, 3.0, delta=0.2)
        self.assertTrue(2.0 <= metrics.wall_thickness_mean <= 3.0)

        # 4. Export
        artifacts = export_results(solid, out_dir, spec_id)
        self.assertTrue(os.path.exists(artifacts["step"]))
        self.assertTrue(os.path.exists(artifacts["stl"]))
        self.assertTrue(os.path.exists(artifacts["manifest"]))

        # 5. Blender render bridge
        render_results = generate_diagnostic_renders(artifacts["stl"], out_dir, spec)
        for view in ["front", "top", "right"]:
            self.assertIn(view, render_results)
            self.assertTrue(render_results[view]["nonempty"])
            self.assertGreater(render_results[view]["fg_pixels"], 1000)

        self.__class__.report["fixtures"][spec_id] = {
            "status": "PASS",
            "metrics": metrics.to_dict(),
            "renders": {v: render_results[v]["path"] for v in render_results}
        }

    def test_02_tapered_container_loft(self):
        """Fixture 2: Section handling and actual wall thickness across loft."""
        spec_id = "fixture2_tapered_container"
        out_dir = os.path.join(OUTPUT_BASE, spec_id)

        spec = ReconstructionSpec(
            spec_id=spec_id,
            geometry=GeometrySpec(
                envelope_type="loft",
                overall_width=80.0,
                overall_length=60.0,
                overall_height=50.0,
                wall_thickness=2.5,
                floor_thickness=3.0,
                scaffold=SectionalScaffold(
                    stations=[
                        SectionStation(station_id="base", z_height=0.0, width=60.0, length=40.0),
                        SectionStation(station_id="top", z_height=50.0, width=80.0, length=60.0)
                    ]
                ),
                thickness_policies=[
                    ThicknessPolicy(region_id="wall", nominal_thickness=2.5, min_thickness=1.8, max_thickness=3.2),
                    ThicknessPolicy(region_id="floor", nominal_thickness=3.0, min_thickness=2.5, max_thickness=3.5)
                ]
            ),
            render_contract=RenderContract(camera_scale=130.0)
        )

        validate_spec(spec)
        solid = build_geometry(spec)
        self.assertTrue(solid.is_valid)

        metrics = validate_geometry(solid, spec, tolerance=1.0)
        self.assertTrue(metrics.cavity_detected)
        self.assertTrue(metrics.top_opening_verified)
        self.assertTrue(len(metrics.wall_thickness_samples) > 0)

        artifacts = export_results(solid, out_dir, spec_id)
        render_results = generate_diagnostic_renders(artifacts["stl"], out_dir, spec)
        self.assertTrue(render_results["front"]["nonempty"])

        self.__class__.report["fixtures"][spec_id] = {
            "status": "PASS",
            "metrics": metrics.to_dict(),
            "renders": {v: render_results[v]["path"] for v in render_results}
        }

    def test_03_asymmetric_calibration_object(self):
        """Fixture 3: Asymmetric object to verify camera orientation, mirroring, and transforms."""
        spec_id = "fixture3_asymmetric_calibrator"
        out_dir = os.path.join(OUTPUT_BASE, spec_id)

        spec = ReconstructionSpec(
            spec_id=spec_id,
            geometry=GeometrySpec(
                envelope_type="asymmetric_calibrator",
                overall_width=80.0,
                overall_length=60.0,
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

        validate_spec(spec)
        solid = build_geometry(spec)
        artifacts = export_results(solid, out_dir, spec_id)
        render_results = generate_diagnostic_renders(artifacts["stl"], out_dir, spec)

        # In Front view (looking +Y), notch is at +X (screen right).
        # Therefore, screen left (-X) has full height material, while screen right (+X) is notched.
        # Centroid X will be displaced to the LEFT of the center of the bounding box!
        front_stats = render_results["front"]
        bbox = front_stats["bbox"] # [min_x, min_y, max_x, max_y]
        mid_x = (bbox[0] + bbox[2]) / 2.0
        centroid_x = front_stats["centroid"][0]

        # Centroid_x must be < mid_x (left of midpoint in image space)
        # If the image was horizontally mirrored, centroid_x would be > mid_x.
        self.assertLess(
            centroid_x,
            mid_x,
            f"Front view silhouette centroid ({centroid_x}) is not left of midpoint ({mid_x}). Mirroring detected!"
        )

        self.__class__.report["fixtures"][spec_id] = {
            "status": "PASS",
            "asymmetry_verified": True,
            "front_centroid_x": centroid_x,
            "front_mid_x": mid_x,
            "renders": {v: render_results[v]["path"] for v in render_results}
        }

    def test_04_deliberately_over_thick_body_rejected(self):
        """Fixture 4: Validator catches the original failure mode (blocky, excessive thickness)."""
        spec_id = "fixture4_over_thick_body"
        spec = ReconstructionSpec(
            spec_id=spec_id,
            geometry=GeometrySpec(
                envelope_type="extrude",
                overall_width=80.0,
                overall_length=60.0,
                overall_height=40.0,
                wall_thickness=22.0, # Deliberately thick walls (only tiny 4mm hole left)
                floor_thickness=20.0, # Deliberately massive floor
                thickness_policies=[
                    ThicknessPolicy(region_id="wall", nominal_thickness=2.5, min_thickness=2.0, max_thickness=3.0),
                    ThicknessPolicy(region_id="floor", nominal_thickness=3.0, min_thickness=2.5, max_thickness=3.5)
                ]
            )
        )

        validate_spec(spec)
        solid = build_geometry(spec)
        
        # Post-build validator must reject this!
        with self.assertRaises(PostBuildValidationError) as cm:
            validate_geometry(solid, spec)

        error_msg = str(cm.exception)
        self.assertTrue(
            "thick block" in error_msg.lower() or "exceeds maximum" in error_msg.lower() or "exceeds limit" in error_msg.lower(),
            f"Expected thick block / thickness error, got: {error_msg}"
        )

        self.__class__.report["fixtures"][spec_id] = {
            "status": "PASS (REJECTED_AS_EXPECTED)",
            "caught_exception": error_msg
        }

    def test_05_closed_top_opening_check(self):
        """Fixture 5: Validator catches missing top opening (sealed top void)."""
        spec_id = "fixture5_closed_top"
        spec = ReconstructionSpec(
            spec_id=spec_id,
            geometry=GeometrySpec(
                envelope_type="extrude",
                overall_width=80.0,
                overall_length=60.0,
                overall_height=40.0,
                wall_thickness=2.5,
                floor_thickness=3.0,
                opening_required=True,
                closed_top=True, # Closed top
                thickness_policies=[
                    ThicknessPolicy(region_id="wall", nominal_thickness=2.5, min_thickness=2.0, max_thickness=3.0),
                    ThicknessPolicy(region_id="floor", nominal_thickness=3.0, min_thickness=2.5, max_thickness=3.5)
                ]
            )
        )

        validate_spec(spec)
        solid = build_geometry(spec)

        with self.assertRaises(PostBuildValidationError) as cm:
            validate_geometry(solid, spec)

        msg = str(cm.exception).lower()
        self.assertTrue("sealed" in msg or "closed" in msg, f"Expected sealed/closed error, got: {msg}")
        self.__class__.report["fixtures"][spec_id] = {
            "status": "PASS (REJECTED_AS_EXPECTED)",
            "caught_exception": str(cm.exception)
        }

    def test_08_adversarial_sealed_roof_with_open_spec(self):
        """Adversarial check: spec declares open top, but geometry has a roof added; validator must reject based on geometry."""
        spec_id = "fixture8_adversarial_sealed_roof"
        spec = ReconstructionSpec(
            spec_id=spec_id,
            geometry=GeometrySpec(
                envelope_type="extrude",
                overall_width=80.0,
                overall_length=60.0,
                overall_height=40.0,
                wall_thickness=2.5,
                floor_thickness=3.0,
                opening_required=True,
                closed_top=False, # Spec explicitly promises open top!
                thickness_policies=[
                    ThicknessPolicy(region_id="wall", nominal_thickness=2.5, min_thickness=2.0, max_thickness=3.0),
                    ThicknessPolicy(region_id="floor", nominal_thickness=3.0, min_thickness=2.5, max_thickness=3.5)
                ]
            )
        )

        validate_spec(spec)
        normal_part = build_geometry(spec)
        
        # Artificially seal the roof on the solid geometry
        with bd.BuildPart() as adv:
            bd.add(normal_part)
            with bd.Locations((0, 0, 39.5)):
                bd.Box(80.0, 60.0, 1.0, align=(bd.Align.CENTER, bd.Align.CENTER, bd.Align.MIN))
        adversarial_solid = adv.part

        # Post-build validator must reject this purely from geometry!
        with self.assertRaises(PostBuildValidationError) as cm:
            validate_geometry(adversarial_solid, spec)

        msg = str(cm.exception).lower()
        self.assertIn("geometric opening check failed", msg)
        self.__class__.report["fixtures"][spec_id] = {
            "status": "PASS (REJECTED_ON_PURE_GEOMETRY)",
            "caught_exception": str(cm.exception)
        }

    def test_09_repeatability_run(self):
        """Repeatability check: re-run identical spec twice and assert equivalence within tolerances."""
        spec_id = "fixture9_repeatability"
        spec = ReconstructionSpec(
            spec_id=spec_id,
            geometry=GeometrySpec(
                envelope_type="extrude",
                overall_width=80.0,
                overall_length=60.0,
                overall_height=40.0,
                wall_thickness=2.5,
                floor_thickness=3.0,
                thickness_policies=[
                    ThicknessPolicy(region_id="wall", nominal_thickness=2.5, min_thickness=2.0, max_thickness=3.0),
                    ThicknessPolicy(region_id="floor", nominal_thickness=3.0, min_thickness=2.5, max_thickness=3.5)
                ]
            )
        )

        # Run 1
        solid1 = build_geometry(spec)
        m1 = validate_geometry(solid1, spec)

        # Run 2
        solid2 = build_geometry(spec)
        m2 = validate_geometry(solid2, spec)

        # Assert identical geometric properties
        self.assertAlmostEqual(m1.solid_volume, m2.solid_volume, places=4)
        self.assertAlmostEqual(m1.measured_floor_thickness, m2.measured_floor_thickness, places=4)
        self.assertAlmostEqual(m1.wall_thickness_mean, m2.wall_thickness_mean, places=4)
        self.assertEqual(m1.resolved_probes, m2.resolved_probes)

        self.__class__.report["fixtures"][spec_id] = {
            "status": "PASS",
            "run1_volume": m1.solid_volume,
            "run2_volume": m2.solid_volume,
            "volume_diff": abs(m1.solid_volume - m2.solid_volume),
            "floor_thickness_diff": abs(m1.measured_floor_thickness - m2.measured_floor_thickness)
        }

    def test_06_invalid_or_unsupported_spec_rejected(self):
        """Fixture 6: Explicit failure in preflight without creating CAD exports."""
        spec_id = "fixture6_unsupported_spec"
        spec = ReconstructionSpec(
            spec_id=spec_id,
            geometry=GeometrySpec(
                overall_width=80.0,
                overall_length=60.0,
                overall_height=40.0,
                unsupported_features=["snap_fit_clips", "side_handle"], # Unsupported
                thickness_policies=[
                    ThicknessPolicy(region_id="wall", nominal_thickness=2.5, min_thickness=2.0, max_thickness=3.0)
                ]
            )
        )

        with self.assertRaises(PreflightError) as cm:
            validate_spec(spec)

        self.assertIn("unsupported features", str(cm.exception).lower())
        self.__class__.report["fixtures"][spec_id] = {
            "status": "PASS (REJECTED_AS_EXPECTED)",
            "caught_exception": str(cm.exception)
        }

    def test_07_stale_output_and_blender_process_failure(self):
        """Fixture 7: Stale render outputs are wiped, and missing STL raises RenderError."""
        spec_id = "fixture7_stale_test"
        out_dir = os.path.join(OUTPUT_BASE, spec_id)
        os.makedirs(out_dir, exist_ok=True)

        # Place a fake stale render file
        stale_file = os.path.join(out_dir, "render_front.png")
        with open(stale_file, "w") as f:
            f.write("fake stale content")

        spec = ReconstructionSpec(
            spec_id=spec_id,
            geometry=GeometrySpec(),
            render_contract=RenderContract(camera_scale=120.0)
        )

        # Pass a nonexistent STL file - must fail and not reuse stale_file
        with self.assertRaises(FileNotFoundError):
            generate_diagnostic_renders("nonexistent.stl", out_dir, spec)

        self.assertTrue(os.path.exists(stale_file)) # Exists because runner exited before view loop
        
        # Now pass an invalid non-STL file that will cause Blender import to fail
        invalid_stl = os.path.join(out_dir, "invalid.stl")
        with open(invalid_stl, "w") as f:
            f.write("corrupted data not an stl")

        with self.assertRaises(RenderError):
            generate_diagnostic_renders(invalid_stl, out_dir, spec)

        # Verify the stale render_front.png was purged by the runner!
        self.assertFalse(
            os.path.exists(stale_file),
            "Stale render file was not wiped when Blender started rendering!"
        )

        self.__class__.report["fixtures"][spec_id] = {
            "status": "PASS",
            "stale_output_protection_verified": True
        }

if __name__ == "__main__":
    unittest.main()
