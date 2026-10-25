"""Unit tests for 2-manifold geometric synthesis, watertightness, and STL/3MF packaging."""

from pathlib import Path
import tempfile
import unittest
import zipfile

import numpy as np
import trimesh

from blender_core.lithophane import (
    ButtressSpec,
    LithophaneSpec,
    MountType,
    ShapeType,
    audit_3mf,
    build_3mf_package,
    export_binary_stl,
    export_calibration_card_stl,
    generate_curved_arc_mesh,
    generate_cylinder_mesh,
    generate_flat_mesh,
    generate_globe_mesh,
    generate_lithophane_mesh,
    generate_step_wedge_card,
)


class TestLithophaneMesh(unittest.TestCase):
    def setUp(self):
        self.tmp_dir = tempfile.TemporaryDirectory()
        self.tmp_path = Path(self.tmp_dir.name)

        # 20x20 test thickness grid (1.0mm to 2.5mm)
        self.grid = np.linspace(1.0, 2.5, 400).reshape(20, 20).astype(np.float32)

    def tearDown(self):
        self.tmp_dir.cleanup()

    def test_flat_mesh_watertightness_and_dimensions(self):
        spec = LithophaneSpec(
            shape=ShapeType.FLAT,
            width_mm=60.0,
            height_mm=40.0,
            min_thickness_mm=0.8,
            max_thickness_mm=2.5,
            mount_type=MountType.FRAME_BORDER,
            buttress=ButtressSpec(enabled=False),
            add_mouse_ears=False,
        )
        verts, faces = generate_flat_mesh(self.grid, spec)
        mesh = trimesh.Trimesh(vertices=verts, faces=faces)

        self.assertTrue(mesh.is_watertight, "Flat lithophane must be strictly watertight 2-manifold")
        self.assertTrue(mesh.is_winding_consistent, "Flat lithophane must have consistent outward winding")
        self.assertGreater(mesh.volume, 0.0, "Volume must be strictly positive")

        # v2 dimensions describe image area; the 3 mm frame is external.
        bounds = mesh.bounds
        dx = bounds[1, 0] - bounds[0, 0]
        dy = bounds[1, 1] - bounds[0, 1]
        dz = bounds[1, 2] - bounds[0, 2]

        self.assertAlmostEqual(dx, 66.0, delta=0.05)
        self.assertAlmostEqual(dz, 46.0, delta=0.05)
        self.assertGreaterEqual(dy, 2.4)

    def test_resource_estimate_matches_generated_regular_grid(self):
        spec = LithophaneSpec(
            width_mm=20.0, height_mm=30.0, pitch_mm=0.5,
            mount_type=MountType.FRAME_BORDER, border_width_mm=3.0,
            buttress=ButtressSpec(enabled=False), add_mouse_ears=False,
        )
        estimate = spec.estimate_panel_resources()
        grid = np.full((estimate["image_rows"], estimate["image_cols"]), 1.5, dtype=np.float32)
        vertices, faces = generate_flat_mesh(grid, spec)
        self.assertEqual(len(vertices), estimate["vertices"])
        self.assertEqual(len(faces), estimate["triangles"])
        output = self.tmp_path / "estimated.stl"
        export_binary_stl(vertices, faces, output)
        self.assertEqual(output.stat().st_size, estimate["binary_stl_bytes"])

    def test_curved_arc_mesh_watertightness(self):
        spec = LithophaneSpec(
            shape=ShapeType.CURVED_ARC,
            width_mm=80.0,
            height_mm=50.0,
            radius_mm=50.0,
            arc_angle_deg=120.0,
            add_mouse_ears=False,
        )
        verts, faces = generate_curved_arc_mesh(self.grid, spec)
        mesh = trimesh.Trimesh(vertices=verts, faces=faces)

        self.assertTrue(mesh.is_watertight, "Curved arc lithophane must be strictly watertight")
        self.assertTrue(mesh.is_winding_consistent, "Curved arc lithophane must have consistent outward winding")
        self.assertGreater(mesh.volume, 0.0, "Volume must be strictly positive")

    def test_cylinder_mesh_watertightness(self):
        spec = LithophaneSpec(
            shape=ShapeType.CYLINDER,
            width_mm=100.0,
            height_mm=50.0,
            radius_mm=30.0,
            add_mouse_ears=False,
        )
        verts, faces = generate_cylinder_mesh(self.grid, spec)
        mesh = trimesh.Trimesh(vertices=verts, faces=faces)

        self.assertTrue(mesh.is_watertight, "360° cylinder must be strictly watertight without boundary seams")
        self.assertTrue(mesh.is_winding_consistent, "Cylinder must have consistent outward winding")
        self.assertGreater(mesh.volume, 0.0, "Volume must be strictly positive")

    def test_globe_mesh_watertightness(self):
        spec = LithophaneSpec(
            shape=ShapeType.GLOBE,
            radius_mm=35.0,
            add_mouse_ears=False,
        )
        verts, faces = generate_globe_mesh(self.grid, spec)
        mesh = trimesh.Trimesh(vertices=verts, faces=faces)

        self.assertTrue(mesh.is_watertight, "Globe lithophane must be strictly watertight")
        self.assertTrue(mesh.is_winding_consistent, "Globe must have consistent outward winding")
        self.assertGreater(mesh.volume, 0.0, "Volume must be strictly positive")

    def test_anti_wobble_buttress_fins(self):
        # High aspect ratio: height 100mm, width 50mm -> H/W = 2.0 > 1.2
        spec = LithophaneSpec(
            shape=ShapeType.FLAT,
            width_mm=50.0,
            height_mm=100.0,
            buttress=ButtressSpec(enabled=True, min_aspect_ratio=1.2, thickness_mm=2.0),
            add_mouse_ears=False,
        )
        verts, faces = generate_flat_mesh(self.grid, spec)
        mesh = trimesh.Trimesh(vertices=verts, faces=faces)

        # Should be strictly watertight and have extended rear bounds (Y < 0)
        self.assertTrue(mesh.is_watertight, "Mesh with buttresses must remain strictly watertight")
        self.assertLess(mesh.bounds[0, 1], 0.0, "Rear buttress fin must extend into negative Y")

    def test_mouse_ear_brims(self):
        spec = LithophaneSpec(
            shape=ShapeType.FLAT,
            width_mm=50.0,
            height_mm=50.0,
            buttress=ButtressSpec(enabled=False),
            add_mouse_ears=True,
            mouse_ear_diameter_mm=15.0,
        )
        verts, faces = generate_flat_mesh(self.grid, spec)
        mesh = trimesh.Trimesh(vertices=verts, faces=faces)

        self.assertTrue(mesh.is_watertight)
        # Mouse ears extend beyond X=0 and X=width
        self.assertLess(mesh.bounds[0, 0], 0.0)
        self.assertGreater(mesh.bounds[1, 0], 50.0)

    def test_binary_stl_round_trip(self):
        spec = LithophaneSpec(shape=ShapeType.FLAT, width_mm=40.0, height_mm=40.0, add_mouse_ears=False, buttress=ButtressSpec(enabled=False))
        verts, faces = generate_flat_mesh(self.grid, spec)

        stl_path = self.tmp_path / "test_out.stl"
        export_binary_stl(verts, faces, stl_path)
        self.assertTrue(stl_path.is_file())

        # Load back with trimesh to verify byte structure
        reloaded = trimesh.load(str(stl_path))
        self.assertEqual(len(reloaded.faces), len(faces))
        self.assertTrue(reloaded.is_watertight)
        self.assertTrue(reloaded.is_winding_consistent)
        self.assertGreater(reloaded.volume, 0.0)

    def test_generic_3mf_packaging(self):
        spec = LithophaneSpec(shape=ShapeType.FLAT, width_mm=40.0, height_mm=40.0, add_mouse_ears=False, buttress=ButtressSpec(enabled=False))
        verts, faces = generate_flat_mesh(self.grid, spec)

        threemf_path = self.tmp_path / "test_out.3mf"
        build_3mf_package({"lithophane": (verts, faces)}, threemf_path)
        self.assertTrue(threemf_path.is_file())

        # Verify zip contents
        with zipfile.ZipFile(threemf_path, "r") as zf:
            names = zf.namelist()
            self.assertIn("3D/3dmodel.model", names)
            self.assertNotIn("Metadata/BambuStudio_Project.json", names)
            self.assertIn("[Content_Types].xml", names)
            self.assertIn("_rels/.rels", names)

        report = audit_3mf(
            threemf_path,
            expected_vertex_count=len(verts),
            expected_face_count=len(faces),
            expected_bounds_mm=np.array([verts.min(axis=0), verts.max(axis=0)]),
        )
        self.assertEqual(report["status"], "PASS")
        self.assertEqual(report["slicer_import"], "BLOCKED")

        damaged = self.tmp_path / "wrong-units.3mf"
        with zipfile.ZipFile(threemf_path) as source, zipfile.ZipFile(damaged, "w") as target:
            for member in source.namelist():
                payload = source.read(member)
                if member == "3D/3dmodel.model":
                    payload = payload.replace(b'unit="millimeter"', b'unit="inch"')
                target.writestr(member, payload)
        damaged_report = audit_3mf(
            damaged,
            expected_vertex_count=len(verts),
            expected_face_count=len(faces),
            expected_bounds_mm=np.array([verts.min(axis=0), verts.max(axis=0)]),
        )
        self.assertEqual(damaged_report["status"], "FAIL")
        self.assertIn("unit", " ".join(damaged_report["errors"]))

    def test_calibration_card_generation(self):
        verts, faces = generate_step_wedge_card()
        mesh = trimesh.Trimesh(vertices=verts, faces=faces)
        self.assertTrue(mesh.is_watertight, "Calibration step-wedge must be watertight")
        self.assertTrue(mesh.is_winding_consistent)
        self.assertGreater(mesh.volume, 0.0)


if __name__ == "__main__":
    unittest.main()
