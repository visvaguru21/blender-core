"""Geometry claims are bound to BREP measurements and an independent STL reload."""
from __future__ import annotations

import math
import json
from pathlib import Path
import struct
import sys
import tempfile
import unittest
from collections import Counter

import trimesh
import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "pipeline" / "geometry"))
from generate import SUPPORTED, build, measure_and_export, platonic_vertices, valid_render_records  # noqa: E402
from artifact_identity import file_sha256, stamp_render_record  # noqa: E402


def export_family_case(entry,directory):
    """Real fresh export in an isolated process, followed by independent reload."""
    record=measure_and_export(entry,Path(directory)/entry['id'])
    mesh=trimesh.load_mesh(Path(directory)/entry['id']/'final.stl',force='mesh')
    observed={'bounds':mesh.bounds.tolist(),'watertight':bool(mesh.is_watertight),
              'winding':bool(mesh.is_winding_consistent),'volume':float(mesh.volume) if mesh.is_watertight else None,
              'area':float(mesh.area),'finite':bool(__import__('numpy').isfinite(mesh.vertices).all())}
    return record,observed


class GeometryPipelineTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        entries = yaml.safe_load((ROOT / "content" / "entries.yaml").read_text())
        cls.entries = {entry["id"]: entry for entry in entries}

    def test_full_geometry_rebuild_retains_only_compatible_render_evidence(self):
        with tempfile.TemporaryDirectory() as temp:
            output = Path(temp)
            for entry_id, anchor_bounds in {
                "same": [[-1.0, -1.0, -1.0], [1.0, 1.0, 1.0]],
                "within-mesh-tolerance": [[-1.004, -1.0, -1.0], [1.004, 1.0, 1.0]],
                "stale": [[-1.2, -1.0, -1.0], [1.0, 1.0, 1.0]],
            }.items():
                folder = output / entry_id / "render"
                folder.mkdir(parents=True)
                (folder.parent / "final.stl").write_bytes(b"mesh")
                for filename in ("beauty.png", "mask.png", "depth.png", "lineart.png"):
                    (folder / filename).write_bytes(b"render")
                (folder / "anchors.json").write_text(json.dumps({"meshBoundsMm": anchor_bounds, "sourceStlSha256": file_sha256(folder.parent / "final.stl")}))

            def render(entry_id):
                record = {"id": entry_id, "image": "render/beauty.png", "mask": "render/mask.png", "anchors": "render/anchors.json", "lineart": "render/lineart.png", "depth": "render/depth.png"}
                if not (output / entry_id / "final.stl").is_file():
                    return record
                geometry = {"id": entry_id, "brepBoundsMm": [[-1, -1, -1], [1, 1, 1]], "stlSha256": file_sha256(output / entry_id / "final.stl")}
                return stamp_render_record(record, geometry, output / entry_id, "cpu")

            geometry = [
                {"id": entry_id, "brepBoundsMm": [[-1, -1, -1], [1, 1, 1]], "stlSha256": file_sha256(output / entry_id / "final.stl") if (output / entry_id / "final.stl").is_file() else "missing"}
                for entry_id in ("same", "within-mesh-tolerance", "stale", "missing-files")
            ]
            retained = valid_render_records(
                {entry_id: render(entry_id) for entry_id in ("same", "within-mesh-tolerance", "stale", "missing-files", "removed")},
                geometry,
                output,
            )
            self.assertEqual(set(retained), {"same", "within-mesh-tolerance"})

    def check_shape(self, entry_id, bbox, volume, tolerance=0.01):
        entry = self.entries[entry_id]
        shape, _ = build(entry)
        self.assertTrue(shape.is_valid, entry_id)
        actual = shape.bounding_box()
        actual_bounds = (actual.min.X, actual.min.Y, actual.min.Z, actual.max.X, actual.max.Y, actual.max.Z)
        for measured, expected in zip(actual_bounds, bbox):
            self.assertAlmostEqual(measured, expected, delta=tolerance, msg=f"{entry_id} BREP bounds")
        self.assertAlmostEqual(shape.volume, volume, delta=max(0.02, volume * 1e-6), msg=f"{entry_id} BREP volume")
        with tempfile.TemporaryDirectory(prefix="shapelex-geometry-") as temp:
            result = measure_and_export(entry, Path(temp) / entry_id)
            mesh = trimesh.load_mesh(Path(temp) / entry_id / "final.stl", force="mesh")
            self.assertTrue(mesh.is_watertight, entry_id)
            self.assertEqual(result["stlWatertight"], True)
            self.assertEqual(len(result["stlSha256"]), 64)
            for measured, expected in zip(mesh.bounds.flatten(), bbox):
                self.assertAlmostEqual(measured, expected, delta=0.02, msg=f"{entry_id} STL bounds")
            self.assertAlmostEqual(mesh.volume, volume, delta=max(2.0, volume * 0.003), msg=f"{entry_id} STL volume")

    def test_hole_families_have_exact_diameter_and_depth(self):
        # Plate fixture dimensions are intentionally derived and documented in generate.py.
        self.check_shape("through-hole", (-20, -20, -6, 20, 20, 6), 40 * 40 * 12 - math.pi * 3.3**2 * 12)
        self.check_shape("blind-hole", (-20, -20, -7, 20, 20, 7), 40 * 40 * 14 - math.pi * 3**2 * 10)
        cb_volume = 60 * 40 * 12 - math.pi * 3.3**2 * 12 - math.pi * (5.5**2 - 3.3**2) * 6.5
        self.check_shape("counterbore", (-30, -20, -6, 30, 20, 6), cb_volume)
        angle, small, large = math.radians(90), 2.5, 5
        sink_depth = (large - small) / math.tan(angle / 2)
        sink_cut = math.pi * small**2 * 12 + math.pi * sink_depth / 3 * (large**2 + large * small + small**2) - math.pi * small**2 * sink_depth
        self.check_shape("countersink", (-20, -20, -6, 20, 20, 6), 40 * 40 * 12 - sink_cut)
        spot_volume = 48 * 48 * 7 - math.pi * 6**2 * 1
        self.check_shape("spotface", (-24, -24, -3.5, 24, 24, 3.5), spot_volume)

    def test_basic_forms_match_stated_dimensions(self):
        round_rect_volume = (40 * 24 - (4 - math.pi) * 5**2) * 8
        self.check_shape("rounded-rectangle", (-20, -12, 0, 20, 12, 8), round_rect_volume)
        annulus_volume = math.pi * (15**2 - 7**2) * 6
        self.check_shape("annulus", (-15, -15, 0, 15, 15, 6), annulus_volume, tolerance=0.02)
        frustum_volume = math.pi * 24 / 3 * (15**2 + 15 * 7.5 + 7.5**2)
        self.check_shape("frustum", (-15, -15, -12, 15, 15, 12), frustum_volume, tolerance=0.02)
        torus_volume = 2 * math.pi**2 * 12 * 4**2
        self.check_shape("torus", (-16, -16, -4, 16, 16, 4), torus_volume, tolerance=0.02)

    def test_primitive_solids_match_explicit_illustrative_dimensions(self):
        # These imported records stay drafts; their values now describe the
        # exact example solids instead of an unbound generic illustration scale.
        self.check_shape("cube", (-20, -20, -20, 20, 20, 20), 40**3)
        self.check_shape("cuboid", (-20, -15, -10, 20, 15, 10), 40 * 30 * 20)
        self.check_shape("cylinder", (-12, -12, -20, 12, 12, 20), math.pi * 12**2 * 40, tolerance=0.02)
        self.check_shape("tube", (-15, -15, -20, 15, 15, 20), math.pi * (15**2 - 10**2) * 40, tolerance=0.02)
        self.check_shape("cone", (-15, -15, -20, 15, 15, 20), math.pi * 15**2 * 40 / 3, tolerance=0.02)
        self.check_shape("sphere", (-15, -15, -15, 15, 15, 15), 4 * math.pi * 15**3 / 3, tolerance=0.02)
        self.check_shape("hemisphere", (-20, -20, 0, 20, 20, 20), 2 * math.pi * 20**3 / 3, tolerance=0.02)
        truncated_pyramid_volume = 30 / 3 * (40**2 + 20**2 + 40 * 20)
        self.check_shape("truncated-pyramid", (-20, -20, 0, 20, 20, 30), truncated_pyramid_volume, tolerance=0.02)
        hexagon_area = 3 * math.sqrt(3) / 2 * 20**2
        self.check_shape("hexagonal-prism", (-20, -10 * math.sqrt(3), 0, 20, 10 * math.sqrt(3), 30), hexagon_area * 30, tolerance=0.02)

    def test_rounded_box_uses_all_sample_dimensions(self):
        length, width, height, radius = 40.0, 30.0, 20.0, 3.0
        a, b, c = length - 2 * radius, width - 2 * radius, height - 2 * radius
        volume = a * b * c + 2 * radius * (a * b + b * c + c * a) + math.pi * radius**2 * (a + b + c) + 4 * math.pi * radius**3 / 3
        self.check_shape("rounded-box", (-20, -15, -10, 20, 15, 10), volume, tolerance=0.03)

    def test_square_pyramid_and_wedge_match_dimensions_and_analytic_volume(self):
        self.check_shape("square-pyramid", (-15, -15, 0, 15, 15, 24), 30**2 * 24 / 3)
        self.check_shape("wedge", (0, 0, 0, 40, 30, 20), 40 * 30 * 20 / 2)
        stepped_volume = math.pi * (15**2 * 12 + 9**2 * 8)
        self.check_shape("stepped-cylinder", (-15, -15, 0, 15, 15, 20), stepped_volume, tolerance=0.02)
        self.check_shape("triangular-pyramid", (0, 0, 0, 30, 30, 24), 30**2 * 24 / 6)
        cap_radius = math.sqrt(2 * 20 * 8 - 8**2)
        cap_volume = math.pi * 8**2 * (3 * 20 - 8) / 3
        self.check_shape("spherical-cap", (-cap_radius, -cap_radius, 12, cap_radius, cap_radius, 20), cap_volume, tolerance=0.03)
        bicone_volume = 2 * math.pi * 15**2 * 20 / 3
        self.check_shape("bicone", (-15, -15, -20, 15, 15, 20), bicone_volume, tolerance=0.03)
        domed_volume = math.pi * 15**2 * 25 + 2 * math.pi * 15**3 / 3
        self.check_shape("cylinder-with-domed-end", (-15, -15, 0, 15, 15, 40), domed_volume, tolerance=0.03)
        oblique_volume = math.pi * 15**2 * 30
        self.check_shape("oblique-cylinder", (-15, -15, 0, 27, 15, 30), oblique_volume, tolerance=0.03)
        zone_volume = math.pi * (20**2 * 15 - (10**3 - (-5)**3) / 3)
        self.check_shape("spherical-zone", (-20, -20, -5, 20, 20, 10), zone_volume, tolerance=0.03)

    def test_prolate_and_oblate_spheroids_use_exact_elliptical_revolutions(self):
        prolate_volume = 4 * math.pi * 15**2 * 20 / 3
        self.check_shape("prolate-spheroid", (-15, -15, -20, 15, 15, 20), prolate_volume, tolerance=0.03)
        oblate_volume = 4 * math.pi * 20**2 * 15 / 3
        self.check_shape("oblate-spheroid", (-20, -20, -15, 20, 20, 15), oblate_volume, tolerance=0.03)

    def test_oblique_cone_keeps_exact_circular_base_and_offset_apex(self):
        radius, height = 15.0, 30.0
        self.check_shape("oblique-cone", (-15, -15, 0, 20, 15, height), math.pi * radius**2 * height / 3, tolerance=0.03)

    def test_oblique_prism_uses_parallel_translated_triangular_ends(self):
        self.check_shape("oblique-prism", (0, 0, 0, 42, 20, 25), 0.5 * 30 * 20 * 25)

    def test_spherical_shell_and_stadium_solid_match_dimensions(self):
        shell_volume = 4 * math.pi * (20**3 - 17**3) / 3
        self.check_shape("spherical-shell", (-20, -20, -20, 20, 20, 20), shell_volume, tolerance=0.03)
        stadium_area = (40 - 16) * 16 + math.pi * 8**2
        self.check_shape("stadium-solid", (-20, -8, 0, 20, 8, 20), stadium_area * 20, tolerance=0.03)

    def test_rounded_cylinder_end_fillets_match_profile_integral(self):
        radius, length, edge_radius = 15.0, 40.0, 3.0
        inset = radius - edge_radius
        volume = math.pi * (radius**2 * (length - 2 * edge_radius) + 2 * inset**2 * edge_radius + inset * math.pi * edge_radius**2 + 4 * edge_radius**3 / 3)
        self.check_shape("rounded-cylinder", (-15, -15, 0, 15, 15, 40), volume, tolerance=0.03)

    def test_partial_torus_matches_major_sweep_and_tube_dimensions(self):
        volume = 2 * math.pi**2 * 12 * 4**2 * 180 / 360
        self.check_shape("partial-torus", (-16, -8, -4, 16, 8, 4), volume, tolerance=0.03)

    def test_biconvex_lens_is_the_intersection_of_two_spheres(self):
        radius, spacing = 15.0, 18.0
        height = 2 * radius - spacing
        volume = math.pi * (4 * radius + spacing) * height**2 / 12
        lens_radius = math.sqrt(radius**2 - (spacing / 2)**2)
        self.check_shape("lens", (-height / 2, -lens_radius, -lens_radius, height / 2, lens_radius, lens_radius), volume, tolerance=0.03)

    def test_chamfered_box_matches_analytic_removed_volume(self):
        length, width, height, chamfer = 40.0, 30.0, 20.0, 3.0
        # Twelve equal-distance edge chamfers remove the twelve edge prisms,
        # with their three-way corner overlaps accounted for exactly.
        removed = 2 * chamfer**2 * (length + width + height) - 16 * chamfer**3 / 3
        volume = length * width * height - removed
        self.check_shape("chamfered-box", (-length / 2, -width / 2, -height / 2, length / 2, width / 2, height / 2), volume)

    def test_obelisk_frustum_and_pyramid_match_analytic_volume(self):
        base, shaft, shaft_height, pyramid_height = 30.0, 22.0, 44.0, 16.0
        volume = shaft_height * (base**2 + shaft**2 + base * shaft) / 3 + shaft**2 * pyramid_height / 3
        total_height = shaft_height + pyramid_height
        self.check_shape("obelisk", (-base / 2, -base / 2, 0, base / 2, base / 2, total_height), volume, tolerance=0.03)

    def test_spherical_sector_revolution_matches_closed_form_volume(self):
        radius, angle = 20.0, math.radians(35.0)
        radial = radius * math.sin(angle)
        volume = 2 * math.pi * radius**3 * (1 - math.cos(angle)) / 3
        self.check_shape("spherical-sector", (-radial, -radial, 0, radial, radial, radius), volume, tolerance=0.03)

    def test_barrel_elliptic_profile_matches_closed_form_volume(self):
        length, end_radius, maximum_radius = 40.0, 15.0, 19.0
        half_length = length / 2
        bulge = maximum_radius - end_radius
        volume = math.pi * (
            2 * half_length * end_radius**2
            + math.pi * half_length * end_radius * bulge
            + 4 * half_length * bulge**2 / 3
        )
        self.check_shape("barrel", (-maximum_radius, -maximum_radius, 0, maximum_radius, maximum_radius, length), volume, tolerance=0.03)

    def test_helical_coil_sweep_matches_wire_volume_and_framing(self):
        coil_diameter, wire_diameter, pitch, turns = 24.0, 3.0, 6.0, 5.0
        tube_radius = wire_diameter / 2
        centerline_radius = coil_diameter / 2 - tube_radius
        path_length = turns * math.hypot(2 * math.pi * centerline_radius, pitch)
        volume = math.pi * tube_radius**2 * path_length
        z_extent = tube_radius * (2 * math.pi * centerline_radius) / math.hypot(2 * math.pi * centerline_radius, pitch)
        outside_radius = centerline_radius + tube_radius
        self.check_shape("helical-coil", (-outside_radius, -outside_radius, -z_extent, outside_radius, outside_radius, pitch * turns + z_extent), volume, tolerance=0.03)

    def test_stellated_octahedron_is_the_union_of_opposing_tetrahedra(self):
        edge = 20.0
        extent = edge / (2 * math.sqrt(2))
        volume = edge**3 / (4 * math.sqrt(2))
        self.check_shape("stellated-octahedron", (-extent, -extent, -extent, extent, extent, extent), volume, tolerance=0.03)

    def test_bore_removes_the_measured_diameter_from_the_fixture_plate(self):
        width, height, thickness, diameter = 60.0, 60.0, 12.0, 20.0
        volume = width * height * thickness - math.pi * (diameter / 2)**2 * thickness
        self.check_shape("bore", (-width / 2, -height / 2, -thickness / 2, width / 2, height / 2, thickness / 2), volume, tolerance=0.03)

    def test_stepped_hole_matches_through_bore_and_counterbore_volume(self):
        width, height, thickness = 60.0, 60.0, 12.0
        upper, lower, depth = 20.0, 12.0, 4.0
        removed = math.pi * (lower / 2)**2 * thickness + math.pi * ((upper / 2)**2 - (lower / 2)**2) * depth
        self.check_shape("stepped-hole", (-width / 2, -height / 2, -thickness / 2, width / 2, height / 2, thickness / 2), width * height * thickness - removed, tolerance=0.03)

    def test_tapered_hole_matches_conical_frustum_volume(self):
        width, height, thickness = 60.0, 60.0, 12.0
        top, bottom = 20.0, 14.0
        removed = math.pi * thickness * ((top / 2)**2 + (top / 2) * (bottom / 2) + (bottom / 2)**2) / 3
        self.check_shape("tapered-hole", (-width / 2, -height / 2, -thickness / 2, width / 2, height / 2, thickness / 2), width * height * thickness - removed, tolerance=0.03)

    def test_clearance_reamed_and_pilot_holes_bind_diameter_and_depth(self):
        clearance_volume = 60 * 40 * 12 - math.pi * (6.6 / 2)**2 * 12
        self.check_shape("clearance-hole", (-30, -20, -6, 30, 20, 6), clearance_volume, tolerance=0.03)
        reamed_volume = 60 * 40 * 12 - math.pi * 4**2 * 12
        self.check_shape("reamed-hole", (-30, -20, -6, 30, 20, 6), reamed_volume, tolerance=0.03)
        pilot_volume = 40 * 40 * 14 - math.pi * 2**2 * 10
        self.check_shape("pilot-hole", (-20, -20, -7, 20, 20, 7), pilot_volume, tolerance=0.03)

    def test_open_slot_and_rectangular_cutouts_match_profile_area(self):
        open_slot_volume = 60 * 30 * 10 - 40 * 8 * 10
        self.check_shape("open-ended-slot", (-30, -15, -5, 30, 15, 5), open_slot_volume)
        plate_volume = 60 * 40 * 10
        self.check_shape("rectangular-cutout", (-30, -20, -5, 30, 20, 5), plate_volume - 20 * 12 * 10)
        rounded_area = 24 * 12 - (4 - math.pi) * 3**2
        self.check_shape("rounded-rectangular-cutout", (-30, -20, -5, 30, 20, 5), plate_volume - rounded_area * 10, tolerance=0.03)

    def test_u_and_v_notches_match_analytic_cut_areas(self):
        plate_volume = 60 * 40 * 10
        v_area = 12 * 10 / 2
        self.check_shape("v-notch", (-30, -20, -5, 30, 20, 5), plate_volume - v_area * 10)
        u_radius = 12 / 2
        u_area = 12 * (16 - u_radius) + math.pi * u_radius**2 / 2
        self.check_shape("u-notch", (-30, -20, -5, 30, 20, 5), plate_volume - u_area * 10, tolerance=0.03)

    def test_keyhole_slot_joins_a_bore_to_a_narrow_connector(self):
        radius, slot_width, slot_length = 7.0, 6.0, 24.0
        chord_y = math.sqrt(radius**2 - (slot_width / 2)**2)
        overlap = slot_width * chord_y + radius**2 * math.acos(chord_y / radius) - chord_y * slot_width / 2
        opening_area = math.pi * radius**2 + slot_width * slot_length - overlap
        self.check_shape("keyhole-slot", (-30, -20, -5, 30, 20, 5), 60 * 40 * 10 - opening_area * 10, tolerance=0.03)

    def test_dovetail_slot_has_a_wider_subsurface_than_its_opening(self):
        removed = 40 * 6 * (8 + 14) / 2
        self.check_shape("dovetail-slot", (-30, -15, -6, 30, 15, 6), 60 * 30 * 12 - removed, tolerance=0.03)

    def test_magnet_counter_and_trench_recesses_match_cut_volumes(self):
        self.check_shape("magnet-pocket", (-30, -20, -5, 30, 20, 5), 60 * 40 * 10 - math.pi * 7.5**2 * 2, tolerance=0.03)
        counter_removed = math.pi * ((10**2 - 5**2) * 2 + 5**2 * 4)
        self.check_shape("counter-recess", (-30, -20, -5, 30, 20, 5), 60 * 40 * 10 - counter_removed, tolerance=0.03)
        self.check_shape("trench", (-30, -15, -5, 30, 15, 5), 60 * 30 * 10 - 40 * 8 * 4)

    def test_collar_shoulder_dome_bump_and_rim_dimensions(self):
        self.check_shape("collar", (-10, -10, 0, 10, 10, 6), math.pi * (10**2 - 6**2) * 6, tolerance=0.03)
        self.check_shape("shoulder", (-10, -10, 0, 10, 10, 28), math.pi * (10**2 * 8 + 6**2 * 20), tolerance=0.03)
        cap_volume = 2 * math.pi * 3**3 / 3
        dome_plate = 40 * 40 * 8
        for entry_id in ("dome", "bump"):
            self.check_shape(entry_id, (-20, -20, -4, 20, 20, 7), dome_plate + cap_volume, tolerance=0.03)
        rim_volume = 60 * 40 * 8 + math.pi * (18**2 - 15**2) * 3
        self.check_shape("rim", (-30, -20, -4, 30, 20, 7), rim_volume, tolerance=0.03)

    def test_web_step_and_plinth_dimensions_and_volumes(self):
        base_volume = 60 * 40 * 8
        self.check_shape("web", (-30, -20, -4, 30, 20, 18), base_volume + 40 * 3 * 14)
        self.check_shape("step", (-30, -20, -4, 30, 20, 10), base_volume + 30 * 20 * 6)
        self.check_shape("plinth", (-20, -15, 0, 20, 15, 12), 40 * 30 * 4 + 24 * 18 * 8)

    def test_hex_bolt_nut_and_washer_match_analytic_volumes(self):
        hex_area = math.sqrt(3) / 2 * 10**2
        hex_radius = 10 / math.sqrt(3)
        bolt_volume = math.pi * 3**2 * 24 + hex_area * 4
        self.check_shape("hex-head-bolt", (-hex_radius, -5, -24, hex_radius, 5, 4), bolt_volume, tolerance=0.03)
        nut_volume = hex_area * 5 - math.pi * 3**2 * 5
        self.check_shape("hex-nut", (-hex_radius, -5, 0, hex_radius, 5, 5), nut_volume, tolerance=0.03)
        washer_volume = math.pi * (9**2 - 3**2) * 2
        self.check_shape("flat-washer", (-9, -9, 0, 9, 9, 2), washer_volume, tolerance=0.03)

    def test_socket_cap_screw_binds_shank_head_and_hex_socket(self):
        socket_area = math.sqrt(3) / 2 * 5**2
        volume = math.pi * 3**2 * 24 + math.pi * 5**2 * 6 - socket_area * 3
        self.check_shape("socket-head-cap-screw", (-5, -5, -24, 5, 5, 6), volume, tolerance=0.03)

    def test_button_and_flat_head_screws_have_measured_head_profiles(self):
        shank = math.pi * 3**2 * 20
        button_cap = math.pi * 3 * (3 * 5**2 + 3**2) / 6
        self.check_shape("button-head-screw", (-5, -5, -20, 5, 5, 3), shank + button_cap, tolerance=0.03)
        flat_head = math.pi * 3 / 3 * (6**2 + 6 * 3 + 3**2)
        self.check_shape("flat-head-screw", (-6, -6, -20, 6, 6, 3), shank + flat_head, tolerance=0.03)

    def test_square_nut_fender_washer_and_flange_nut_dimensions(self):
        square_nut_volume = (10**2 - math.pi * 3**2) * 5
        self.check_shape("square-nut", (-5, -5, 0, 5, 5, 5), square_nut_volume, tolerance=0.03)
        fender_volume = math.pi * (15**2 - 3**2) * 2
        self.check_shape("fender-washer", (-15, -15, 0, 15, 15, 2), fender_volume, tolerance=0.03)
        hex_area = math.sqrt(3) / 2 * 10**2
        flange_volume = math.pi * (7**2 - 3**2) + hex_area * 5 - math.pi * 3**2 * 5
        self.check_shape("flange-nut", (-7, -7, 0, 7, 7, 6), flange_volume, tolerance=0.03)

    def test_through_slot_removes_a_stadium_prism(self):
        plate_width, plate_height, thickness = 60.0, 30.0, 10.0
        length, width = 40.0, 12.0
        area = (length - width) * width + math.pi * (width / 2)**2
        self.check_shape("through-slot", (-plate_width / 2, -plate_height / 2, -thickness / 2, plate_width / 2, plate_height / 2, thickness / 2), plate_width * plate_height * thickness - area * thickness, tolerance=0.03)

    def test_blind_slot_removes_stadium_area_to_specified_depth(self):
        plate_width, plate_height, thickness = 60.0, 30.0, 10.0
        length, width, depth = 40.0, 12.0, 6.0
        area = (length - width) * width + math.pi * (width / 2)**2
        self.check_shape("blind-slot", (-plate_width / 2, -plate_height / 2, -thickness / 2, plate_width / 2, plate_height / 2, thickness / 2), plate_width * plate_height * thickness - area * depth, tolerance=0.03)

    def test_standoff_boss_and_through_hole_match_analytic_volume(self):
        plate_width, plate_height, thickness = 60.0, 30.0, 8.0
        outer, inner, height = 14.0, 5.0, 18.0
        volume = plate_width * plate_height * thickness - math.pi * (inner / 2)**2 * thickness
        volume += math.pi * ((outer / 2)**2 - (inner / 2)**2) * height
        self.check_shape("standoff", (-plate_width / 2, -plate_height / 2, -thickness / 2, plate_width / 2, plate_height / 2, thickness / 2 + height), volume, tolerance=0.03)

    def test_locating_pin_fuses_to_fixture_plate(self):
        plate_width, plate_height, thickness = 60.0, 30.0, 8.0
        diameter, height = 8.0, 20.0
        volume = plate_width * plate_height * thickness + math.pi * (diameter / 2)**2 * height
        self.check_shape("pin", (-plate_width / 2, -plate_height / 2, -thickness / 2, plate_width / 2, plate_height / 2, thickness / 2 + height), volume, tolerance=0.03)

    def test_pad_fuses_to_fixture_plate_with_declared_footprint(self):
        plate_width, plate_height, thickness = 60.0, 40.0, 8.0
        pad_length, pad_width, height = 30.0, 20.0, 6.0
        volume = plate_width * plate_height * thickness + pad_length * pad_width * height
        self.check_shape("pad", (-plate_width / 2, -plate_height / 2, -thickness / 2, plate_width / 2, plate_height / 2, thickness / 2 + height), volume, tolerance=0.03)

    def test_screw_boss_with_pilot_bore_matches_analytic_volume(self):
        plate_width, plate_height, thickness = 50.0, 40.0, 8.0
        outer, inner, height = 12.0, 4.0, 10.0
        volume = plate_width * plate_height * thickness - math.pi * (inner / 2)**2 * thickness
        volume += math.pi * ((outer / 2)**2 - (inner / 2)**2) * height
        self.check_shape("screw-boss", (-plate_width / 2, -plate_height / 2, -thickness / 2, plate_width / 2, plate_height / 2, thickness / 2 + height), volume, tolerance=0.03)

    def test_post_cylinder_matches_analytic_fused_volume(self):
        plate_width, plate_height, thickness = 50.0, 40.0, 8.0
        diameter, height = 10.0, 25.0
        volume = plate_width * plate_height * thickness + math.pi * (diameter / 2)**2 * height
        self.check_shape("post", (-plate_width / 2, -plate_height / 2, -thickness / 2, plate_width / 2, plate_height / 2, thickness / 2 + height), volume, tolerance=0.03)

    def test_tab_matches_analytic_fused_volume(self):
        plate_width, plate_height, thickness = 50.0, 40.0, 8.0
        tab_length, tab_width, height = 20.0, 12.0, 5.0
        volume = plate_width * plate_height * thickness + tab_length * tab_width * height
        self.check_shape("tab", (-plate_width / 2, -plate_height / 2, -thickness / 2, plate_width / 2, plate_height / 2, thickness / 2 + height), volume, tolerance=0.03)

    def test_open_pocket_removes_the_declared_rectangular_volume(self):
        plate_width, plate_height, thickness = 60.0, 40.0, 12.0
        length, width, depth = 40.0, 18.0, 5.0
        volume = plate_width * plate_height * thickness - length * width * depth
        self.check_shape("open-pocket", (-plate_width / 2, -plate_height / 2, -thickness / 2, plate_width / 2, plate_height / 2, thickness / 2), volume, tolerance=0.03)

    def test_stepped_pocket_removes_each_depth_band_once(self):
        plate_width, plate_height, thickness = 60.0, 40.0, 12.0
        removed = 30.0 * 22.0 * 3.0 + 16.0 * 10.0 * 3.0
        volume = plate_width * plate_height * thickness - removed
        self.check_shape("stepped-pocket", (-plate_width / 2, -plate_height / 2, -thickness / 2, plate_width / 2, plate_height / 2, thickness / 2), volume, tolerance=0.03)

    def test_face_groove_matches_annular_recess_volume(self):
        plate_width, plate_height, thickness = 60.0, 60.0, 10.0
        outer, inner, depth = 30.0, 20.0, 2.0
        removed = math.pi * ((outer / 2)**2 - (inner / 2)**2) * depth
        self.check_shape("face-groove", (-plate_width / 2, -plate_height / 2, -thickness / 2, plate_width / 2, plate_height / 2, thickness / 2), plate_width * plate_height * thickness - removed, tolerance=0.03)

    def test_v_groove_removes_triangular_prism_volume(self):
        plate_width, plate_height, thickness = 60.0, 30.0, 10.0
        length, width, depth = 40.0, 10.0, 5.0
        volume = plate_width * plate_height * thickness - length * width * depth / 2
        self.check_shape("v-groove", (-plate_width / 2, -plate_height / 2, -thickness / 2, plate_width / 2, plate_height / 2, thickness / 2), volume, tolerance=0.03)

    def test_square_groove_removes_rectangular_prism_volume(self):
        plate_width, plate_height, thickness = 60.0, 30.0, 10.0
        length, width, depth = 40.0, 10.0, 5.0
        volume = plate_width * plate_height * thickness - length * width * depth
        self.check_shape("square-groove", (-plate_width / 2, -plate_height / 2, -thickness / 2, plate_width / 2, plate_height / 2, thickness / 2), volume, tolerance=0.03)

    def test_dovetail_groove_matches_trapezoidal_prism_volume(self):
        plate_width, plate_height, thickness = 60.0, 30.0, 12.0
        length, top, bottom, depth = 40.0, 8.0, 14.0, 6.0
        removed = length * depth * (top + bottom) / 2
        self.check_shape("dovetail-groove", (-plate_width / 2, -plate_height / 2, -thickness / 2, plate_width / 2, plate_height / 2, thickness / 2), plate_width * plate_height * thickness - removed, tolerance=0.03)

    def test_clipped_corner_removes_a_triangular_prism(self):
        width, height, thickness, clip = 60.0, 40.0, 10.0, 8.0
        removed = clip**2 * thickness / 2
        self.check_shape("clipped-corner", (-width / 2, -height / 2, -thickness / 2, width / 2, height / 2, thickness / 2), width * height * thickness - removed, tolerance=0.03)

    def test_notched_corner_removes_a_rectangular_prism(self):
        width, height, thickness = 60.0, 40.0, 10.0
        notch_length, notch_width = 12.0, 8.0
        volume = width * height * thickness - notch_length * notch_width * thickness
        self.check_shape("notched-corner", (-width / 2, -height / 2, -thickness / 2, width / 2, height / 2, thickness / 2), volume, tolerance=0.03)

    def test_3d_corner_chamfers_remove_a_tetrahedral_volume(self):
        width, height, thickness, clip = 60.0, 40.0, 20.0, 6.0
        volume = width * height * thickness - clip**3 / 6
        bounds = (-width / 2, -height / 2, -thickness / 2, width / 2, height / 2, thickness / 2)
        self.check_shape("beveled-corner-3d", bounds, volume, tolerance=0.03)
        self.check_shape("chamfered-vertex", bounds, volume, tolerance=0.03)

    def test_primitive_solid_builders_reject_impossible_dimensions(self):
        invalid = [
            ("cube", {"edge": -40}),
            ("cuboid", {"width": 40, "depth": 30, "height": 0}),
            ("cylinder", {"diameter": 24, "height": -40}),
            ("tube", {"outer diameter": 20, "inner diameter": 20, "length": 40}),
            ("cone", {"base diameter": 30, "height": 0}),
            ("sphere", {"diameter": 0}),
            ("hemisphere", {"diameter": -40}),
            ("truncated-pyramid", {"base width": 40, "top width": 40, "height": 30}),
            ("hexagonal-prism", {"across corners": 40, "length": 0}),
            ("rounded-box", {"length": 40, "width": 30, "height": 20, "radius": 10}),
            ("spherical-cap", {"sphere radius": 20, "cap height": 41}),
            ("cylinder-with-domed-end", {"diameter": 30, "straight length": 25, "dome height": 14}),
            ("spherical-zone", {"sphere radius": 20, "zone height": 15, "zone center offset": 13}),
            ("prolate-spheroid", {"equatorial diameter": 30, "polar diameter": 30}),
            ("oblate-spheroid", {"equatorial diameter": 40, "polar diameter": 40}),
            ("spherical-shell", {"outer diameter": 40, "wall thickness": 20}),
            ("stadium-solid", {"overall length": 40, "width": 41, "depth": 20}),
            ("rounded-cylinder", {"diameter": 30, "length": 40, "edge radius": 15}),
            ("partial-torus", {"major radius": 12, "tube radius": 4, "sweep angle": 360}),
            ("lens", {"sphere diameter": 30, "center spacing": 30}),
            ("chamfered-box", {"length": 40, "width": 30, "height": 20, "chamfer": 10}),
            ("obelisk", {"base width": 30, "shaft width": 30, "shaft height": 44, "pyramid height": 16}),
            ("spherical-sector", {"sphere radius": 20, "sector angle": 90}),
            ("barrel", {"overall length": 40, "end diameter": 38, "maximum diameter": 38}),
            ("helical-coil", {"coil diameter": 24, "wire diameter": 3, "pitch": 3, "turns": 5}),
            ("bore", {"diameter": 60, "plate width": 60, "plate height": 60, "plate thickness": 12}),
            ("stepped-hole", {"upper diameter": 20, "lower diameter": 20, "upper depth": 4, "plate width": 60, "plate height": 60, "plate thickness": 12}),
            ("tapered-hole", {"top diameter": 20, "bottom diameter": 20, "plate width": 60, "plate height": 60, "plate thickness": 12}),
            ("blind-slot", {"overall length": 40, "width": 12, "depth": 10, "plate width": 60, "plate height": 30, "plate thickness": 10}),
            ("standoff", {"outer diameter": 14, "hole diameter": 14, "height": 18, "plate width": 60, "plate height": 30, "plate thickness": 8}),
            ("pin", {"diameter": 60, "height": 20, "plate width": 60, "plate height": 30, "plate thickness": 8}),
            ("pad", {"pad length": 60, "pad width": 20, "height": 6, "plate width": 60, "plate height": 40, "plate thickness": 8}),
            ("screw-boss", {"outer diameter": 12, "hole diameter": 12, "height": 10, "plate width": 50, "plate height": 40, "plate thickness": 8}),
            ("post", {"diameter": 50, "height": 25, "plate width": 50, "plate height": 40, "plate thickness": 8}),
            ("tab", {"pad length": 50, "pad width": 12, "height": 5, "plate width": 50, "plate height": 40, "plate thickness": 8}),
            ("open-pocket", {"pocket length": 40, "pocket width": 18, "depth": 12, "plate width": 60, "plate height": 40, "plate thickness": 12}),
            ("stepped-pocket", {"upper length": 30, "upper width": 22, "upper depth": 3, "lower length": 30, "lower width": 10, "additional depth": 3, "plate width": 60, "plate height": 40, "plate thickness": 12}),
            ("face-groove", {"outer diameter": 30, "inner diameter": 30, "depth": 2, "plate width": 60, "plate height": 60, "plate thickness": 10}),
            ("v-groove", {"groove length": 40, "groove width": 10, "depth": 10, "plate width": 60, "plate height": 30, "plate thickness": 10}),
            ("dovetail-groove", {"groove length": 40, "top width": 14, "bottom width": 14, "depth": 6, "plate width": 60, "plate height": 30, "plate thickness": 12}),
            ("clipped-corner", {"clip width": 40, "plate width": 60, "plate height": 40, "plate thickness": 10}),
            ("notched-corner", {"notch length": 60, "notch width": 8, "plate width": 60, "plate height": 40, "plate thickness": 10}),
            ("beveled-corner-3d", {"clip size": 20, "plate width": 60, "plate height": 40, "plate thickness": 20}),
        ]
        for entry_id, replacements in invalid:
            entry = dict(self.entries[entry_id])
            entry["sampleDims"] = [
                {**dim, "value": replacements[dim["label"].casefold()]}
                for dim in entry["sampleDims"]
            ]
            with self.subTest(entry=entry_id), self.assertRaises(ValueError):
                build(entry)

    def test_additional_prismatic_and_drafted_forms_use_sample_dimensions(self):
        capsule_volume = ((40 - 16) * 16 + math.pi * 8**2) * 8
        self.check_shape("capsule", (-20, -8, 0, 20, 8, 8), capsule_volume, tolerance=0.02)
        triangle_height = 20 * math.sqrt(3) / 2
        self.check_shape(
            "triangular-prism",
            (-10, 0, 0, 10, triangle_height, 32),
            0.5 * 20 * triangle_height * 32,
            tolerance=0.02,
        )
        top = 24 - 2 * 20 * math.tan(math.radians(2))
        draft_volume = 20 / 3 * (24**2 + top**2 + 24 * top)
        self.check_shape("draft-angle", (-12, -12, 0, 12, 12, 20), draft_volume, tolerance=0.03)

    def test_platonic_solids_match_regular_edge_lengths_and_analytic_volumes(self):
        phi = (1 + math.sqrt(5)) / 2
        tetra_edge = 24
        self.check_shape(
            "tetrahedron",
            (-tetra_edge / 2, -tetra_edge / 2, -tetra_edge / (2 * math.sqrt(2)),
             tetra_edge / 2, tetra_edge / 2, tetra_edge / (2 * math.sqrt(2))),
            tetra_edge**3 / (6 * math.sqrt(2)),
            tolerance=0.02,
        )
        octa_edge = 20
        octa_extent = octa_edge / math.sqrt(2)
        self.check_shape(
            "octahedron",
            (-octa_extent,) * 3 + (octa_extent,) * 3,
            math.sqrt(2) * octa_edge**3 / 3,
            tolerance=0.02,
        )
        dodeca_edge = 12
        dodeca_extent = dodeca_edge * phi**2 / 2
        self.check_shape(
            "dodecahedron",
            (-dodeca_extent,) * 3 + (dodeca_extent,) * 3,
            (15 + 7 * math.sqrt(5)) * dodeca_edge**3 / 4,
            tolerance=0.02,
        )
        icosa_edge = 16
        icosa_extent = icosa_edge * phi / 2
        self.check_shape(
            "icosahedron",
            (-icosa_extent,) * 3 + (icosa_extent,) * 3,
            5 * (3 + math.sqrt(5)) * icosa_edge**3 / 12,
            tolerance=0.02,
        )

    def test_supported_archimedean_and_named_polyhedra_bind_edge_dimension(self):
        entries = [entry for entry in self.entries.values() if entry["category"] == "polyhedron"]
        measured = 0
        for entry in entries:
            self.assertIn(entry["variant"], SUPPORTED, entry["id"])
            shape, parameters = build(entry)
            measured += 1
            edge = float(next(dim["value"] for dim in entry["sampleDims"] if dim["label"].casefold() == "edge"))
            self.assertTrue(shape.is_valid, entry["id"])
            self.assertAlmostEqual(parameters["edge"], edge)
            edge_lengths = [float(brep_edge.length) for brep_edge in shape.edges()]
            self.assertTrue(edge_lengths, entry["id"])
            if entry["id"] == "stellated-octahedron":
                tetrahedron = platonic_vertices("tetrahedron", parameters["edge"])
                component_edges = [math.dist(a, b) for i, a in enumerate(tetrahedron) for b in tetrahedron[i + 1:]]
                self.assertAlmostEqual(min(component_edges), edge, delta=0.02, msg="stellated-octahedron component edge")
            elif entry["id"] == "geodesic-dome":
                self.assertTrue(any(abs(length - edge) < 1e-6 for length in edge_lengths))
                # Equator clipping splits some struts; Edge describes the
                # original sphere's shorter uncut strut, not a split rim edge.
            else:
                self.assertAlmostEqual(min(edge_lengths), edge, delta=0.02, msg=f"{entry['id']} minimum edge")
        self.assertEqual(measured, 22)

    def test_archimedean_solids_have_regular_faces_and_equal_edges(self):
        topology = {
            "truncated-tetrahedron": (12, 18, {3: 4, 6: 4}),
            "cuboctahedron": (12, 24, {3: 8, 4: 6}),
            "truncated-cube": (24, 36, {3: 8, 8: 6}),
            "truncated-octahedron": (24, 36, {4: 6, 6: 8}),
            "rhombicuboctahedron": (24, 48, {3: 8, 4: 18}),
            "truncated-icosahedron": (60, 90, {5: 12, 6: 20}),
            "icosidodecahedron": (30, 60, {3: 20, 5: 12}),
            "snub-cube": (24, 60, {3: 32, 4: 6}),
        }
        for entry_id, (vertices, edges, faces) in topology.items():
            with self.subTest(entry_id=entry_id):
                shape, parameters = build(self.entries[entry_id])
                edge = parameters["edge"]
                self.assertEqual(len(shape.vertices()), vertices)
                self.assertEqual(len(shape.edges()), edges)
                self.assertEqual(Counter(len(face.edges()) for face in shape.faces()), faces)
                for measured in shape.edges():
                    self.assertAlmostEqual(measured.length, edge, delta=1e-6)
                radii = [math.sqrt(sum(value**2 for value in tuple(vertex))) for vertex in shape.vertices()]
                self.assertLess(max(radii) - min(radii), 1e-6)
                for face in shape.faces():
                    sides = len(face.edges())
                    area = sides * edge**2 / (4 * math.tan(math.pi / sides))
                    self.assertAlmostEqual(face.area, area, delta=1e-5)

    def test_corrected_uniform_solids_have_analytic_bounds_and_volume(self):
        edge = 20
        extent = edge / (2 * (math.sqrt(2) - 1))
        self.check_shape("truncated-cube", (-extent,) * 3 + (extent,) * 3,
                         7 / 3 * (3 + 2 * math.sqrt(2)) * edge**3)
        extent = (1 + math.sqrt(2)) * edge / 2
        self.check_shape("rhombicuboctahedron", (-extent,) * 3 + (extent,) * 3,
                         (4 + 10 * math.sqrt(2) / 3) * edge**3)
        # Independent closed form for the positive tribonacci root.
        t = (1 + (19 + 3 * math.sqrt(33))**(1 / 3) + (19 - 3 * math.sqrt(33))**(1 / 3)) / 3
        scale = edge / math.sqrt(2 * (1 + 1 / t**2))
        extent = t * scale
        radius_squared = scale**2 * (1 + t**2 + 1 / t**2)
        volume = (32 * math.sqrt(3) / 4 * edge**2 * math.sqrt(radius_squared - edge**2 / 3)
                  + 6 * edge**2 * math.sqrt(radius_squared - edge**2 / 2)) / 3
        self.check_shape("snub-cube", (-extent,) * 3 + (extent,) * 3, volume)

    def test_trapezohedron_has_ten_congruent_kites(self):
        shape, parameters = build(self.entries["trapezohedron"])
        self.assertEqual((len(shape.vertices()), len(shape.edges()), len(shape.faces())), (12, 20, 10))
        edge = parameters["edge"]
        phi = (1 + math.sqrt(5)) / 2
        areas = []
        for face in shape.faces():
            lengths = sorted(brep_edge.length for brep_edge in face.edges())
            self.assertEqual(len(lengths), 4)
            for length, expected in zip(lengths, (edge, edge, edge * phi**2, edge * phi**2)):
                self.assertAlmostEqual(length, expected, delta=1e-6)
            areas.append(face.area)
        self.assertLess(max(areas) - min(areas), 1e-5)
        with tempfile.TemporaryDirectory() as temp:
            result = measure_and_export(self.entries["trapezohedron"], Path(temp))
            mesh = trimesh.load_mesh(Path(temp) / "final.stl", force="mesh")
            self.assertTrue(mesh.is_watertight)
            self.assertAlmostEqual(mesh.volume, shape.volume, delta=shape.volume * 1e-6)

    def test_geodesic_dome_is_exactly_half_the_same_sphere(self):
        sphere, _ = build(self.entries["geodesic-sphere"])
        dome, _ = build(self.entries["geodesic-dome"])
        self.assertEqual(len(sphere.faces()), 80)
        self.assertEqual(Counter(len(face.edges()) for face in dome.faces()), {3: 44, 12: 1})
        self.assertAlmostEqual(dome.volume, sphere.volume / 2, delta=1e-6)
        bounds = dome.bounding_box()
        self.assertAlmostEqual(bounds.min.Z, 0, delta=1e-6)
        self.assertAlmostEqual(bounds.max.Z, sphere.bounding_box().max.Z, delta=1e-6)
        self.assertAlmostEqual(bounds.size.X, sphere.bounding_box().size.X, delta=1e-6)
        self.assertAlmostEqual(bounds.size.Y, sphere.bounding_box().size.Y, delta=1e-6)
        with tempfile.TemporaryDirectory() as temp:
            measure_and_export(self.entries["geodesic-dome"], Path(temp))
            mesh = trimesh.load_mesh(Path(temp) / "final.stl", force="mesh")
            self.assertTrue(mesh.is_watertight)
            self.assertAlmostEqual(mesh.volume, sphere.volume / 2, delta=sphere.volume * 1e-6)

    def test_helix_and_compression_spring_bind_coil_dimensions(self):
        for entry_id, diameter_key, expected_turns in (
            ("helix", "diameter", 3),
            ("coil-spring", "outside diameter", 6),
        ):
            entry = self.entries[entry_id]
            shape, parameters = build(entry)
            self.assertTrue(shape.is_valid, entry_id)
            bounds = shape.bounding_box()
            expected_diameter = parameters[diameter_key]
            self.assertAlmostEqual(bounds.size.X, expected_diameter, delta=0.02)
            self.assertAlmostEqual(bounds.size.Y, expected_diameter, delta=0.02)
            self.assertEqual(parameters["fixture turns"], expected_turns)
            self.assertGreater(parameters["path height"], 0)
            with tempfile.TemporaryDirectory(prefix=f"shapelex-{entry_id}-") as temp:
                result = measure_and_export(entry, Path(temp) / entry_id)
                mesh = trimesh.load_mesh(Path(temp) / entry_id / "final.stl", force="mesh")
                self.assertTrue(mesh.is_watertight, entry_id)
                self.assertAlmostEqual(mesh.volume, result["stlVolumeMm3"], delta=0.02)

    def test_bullnose_flange_and_bezel_setting_have_dimension_bound_solids(self):
        radius, length = 5, 40
        bullnose_area = 2 * radius * radius + math.pi * radius**2 / 2
        self.check_shape("bullnose", (-20, -5, -5, 20, 5, 5), bullnose_area * length, tolerance=0.02)

        flange_volume = 40 * 24 * 1.5 + 40 * 1.5 * 12 - 40 * 1.5**2 + 40 * 2**2 * (1 - math.pi / 4)
        self.check_shape("flange", (-20, -12, 0, 20, 12, 12), flange_volume, tolerance=0.03)

        setting_volume = math.pi * (15 + 18.45 + 5.655 - 0.9)
        self.check_shape("bezel-setting", (-5, -5, 0, 5, 5, 3.05), setting_volume, tolerance=0.02)

    def test_arch_uses_span_and_rise_for_a_closed_voussoir_profile(self):
        span, rise, thickness, depth = 40.0, 12.0, 4.0, 8.0
        radius = (span**2 / 4 + rise**2) / (2 * rise)
        center_y = rise - radius
        inner_radius = radius - thickness

        def segment_area(circle_radius):
            theta = 2 * math.acos(-center_y / circle_radius)
            return 0.5 * circle_radius**2 * (theta - math.sin(theta))

        arch_area = segment_area(radius) - segment_area(inner_radius)
        self.check_shape("arch", (-20, 0, 0, 20, 12, 8), arch_area * depth, tolerance=0.03)

    def test_twist_uses_total_rotation_along_a_closed_extrusion(self):
        half_diagonal = 10 * math.sqrt(2)
        self.check_shape(
            "twist",
            (-half_diagonal, -half_diagonal, 0, half_diagonal, half_diagonal, 40),
            20 * 20 * 40,
            tolerance=0.03,
        )

    def test_enclosure_and_fabrication_features_use_sample_dimensions(self):
        corner_loss = 4 - math.pi
        rounded_area = lambda width, height, radius: width*height - corner_loss*radius**2
        bezel_volume = (rounded_area(80, 50, 3) * 16
                        - rounded_area(60, 35, 2) * 1
                        + (rounded_area(64, 39, 4) - rounded_area(60, 35, 2)) * 1.5)
        self.check_shape("bezel", (-40, -25, -8, 40, 25, 9.5), bezel_volume)
        fillet_volume = rounded_area(60, 40, 6) * 20
        self.check_shape("fillet", (-30, -20, -10, 30, 20, 10), fillet_volume)
        lip_volume = 40 * 30 * 12 + ((46 * 36) - (40 * 30)) * 2 + ((46 * 36) - (40 * 30)) * 0.1
        self.check_shape("lip", (-23, -18, -6, 23, 18, 8), lip_volume)
        self.check_shape("fillet-weld", (0, 0, 0, 6, 6, 30), 0.5 * 6**2 * 30)

    def test_deformation_construction_and_snap_fit_models(self):
        angle = math.radians(3)
        top = 20 - 2 * 40 * math.tan(angle)
        taper_volume = 40 / 3 * (20**2 + top**2 + 20 * top)
        self.check_shape("taper", (-10, -10, 0, 10, 10, 40), taper_volume, tolerance=0.02)
        self.check_shape("thicken", (-20, -20, -5, 20, 20, 5), 40 * 40 * 10 - 36 * 36 * 8)
        self.check_shape("face-offset", (-20, -15, -6, 28, 15, 6), 40 * 30 * 12 + 8 * 30 * 12)
        self.check_shape("snap-fit", (-20, -6, -3, 20, 6, 23), 2880 + 80 + 9 - 3)

    def test_elephant_foot_compensation_insets_only_the_first_layer(self):
        inset, layer = 0.2, 0.2
        width, depth, height = 40.0, 30.0, 10.0
        expected_volume = (width - 2 * inset) * (depth - 2 * inset) * layer + width * depth * (height - layer)
        self.check_shape("elephant-foot-compensation", (-20, -15, 0, 20, 15, 10), expected_volume)
        entry = self.entries["elephant-foot-compensation"]
        for index in range(2):
            changed = {**entry, "sampleDims": [dict(dim) for dim in entry["sampleDims"]]}
            changed["sampleDims"][index]["value"] += 0.1
            self.assertNotAlmostEqual(build(changed)[0].volume, expected_volume, delta=0.01)

    def test_dovetail_joint_uses_matching_angle_bound_male_and_female_parts(self):
        width, angle_degrees, depth, thickness = 24.0, 10.0, 12.0, 12.0
        tip_width = width + 2 * depth * math.tan(math.radians(angle_degrees))
        socket_start = 0.2
        socket_end = depth + 0.1
        socket_start_width = width + 0.2 + (socket_start + 0.1) / (depth + 0.2) * (tip_width - width)
        socket_area = (socket_start_width + tip_width + 0.2) / 2 * (socket_end - socket_start)
        expected_volume = 2 * 24 * 40 * thickness + ((width + tip_width) / 2 * depth * thickness) - socket_area * thickness
        self.check_shape("dovetail-joint", (-24, -20, 0, 24.2, 20, 12), expected_volume)
        shape, parameters = build(self.entries["dovetail-joint"])
        self.assertEqual(len(shape.solids()), 2)
        self.assertAlmostEqual(parameters["tail tip width"], tip_width, places=6)
        male, female = shape.solids()
        intersection = male & female
        self.assertTrue(intersection is None or intersection.volume < 1e-5)
        for index in range(2):
            changed = {**self.entries["dovetail-joint"], "sampleDims": [dict(dim) for dim in self.entries["dovetail-joint"]["sampleDims"]]}
            changed["sampleDims"][index]["value"] += 1
            self.assertNotAlmostEqual(build(changed)[0].volume, expected_volume, delta=0.01)

    def test_rack_and_pinion_is_a_clearance_checked_two_part_gear_pair(self):
        entry = self.entries["rack-and-pinion"]
        shape, parameters = build(entry)
        bounds = shape.bounding_box()
        bbox = (bounds.min.X, bounds.min.Y, bounds.min.Z, bounds.max.X, bounds.max.Y, bounds.max.Z)
        self.check_shape("rack-and-pinion", bbox, shape.volume, tolerance=0.01)
        parts = shape.solids()
        self.assertEqual(len(parts), 2)
        intersection = parts[0] & parts[1]
        self.assertTrue(intersection is None or intersection.volume < 1e-5)
        self.assertAlmostEqual(parameters["pitch diameter"], 2 * parameters["module"] * parameters["pinion teeth"] / 2)
        self.assertAlmostEqual(parameters["rack pitch"], math.pi * parameters["module"])
        self.assertAlmostEqual(bbox[5] - bbox[2], parameters["face width"])
        for index in range(2):
            changed = {**entry, "sampleDims": [dict(dim) for dim in entry["sampleDims"]]}
            changed["sampleDims"][index]["value"] += 1 if index == 1 else 0.2
            self.assertNotAlmostEqual(build(changed)[0].volume, shape.volume, delta=0.01)

    def test_power_transmission_shafts_and_key_match_analytic_geometry(self):
        stepped = math.pi * (12**2 * 20 + 8**2 * 40)
        self.check_shape("stepped-shaft", (-12, -12, -30, 12, 12, 30), stepped, tolerance=0.03)

        radius, flat_depth, shaft_length = 10.0, 2.0, 30.0
        cap_area = radius**2 * math.acos((radius - flat_depth) / radius) - (radius - flat_depth) * math.sqrt(2 * radius * flat_depth - flat_depth**2)
        round_shaft = math.pi * radius**2 * shaft_length
        self.check_shape("d-flat", (-10, -8, -15, 10, 10, 15), round_shaft - cap_area * shaft_length, tolerance=0.03)
        self.check_shape("double-d-shaft", (-10, -8, -15, 10, 8, 15), round_shaft - 2 * cap_area * shaft_length, tolerance=0.03)

        hex_area = math.sqrt(3) / 2 * 18**2
        self.check_shape("hex-shaft", (-18 / math.sqrt(3), -9, 0, 18 / math.sqrt(3), 9, 30), hex_area * 30, tolerance=0.03)
        hollow_volume = math.pi * (12**2 - 6**2) * 40
        self.check_shape("hollow-shaft", (-12, -12, -20, 12, 12, 20), hollow_volume, tolerance=0.03)

        slot_half = 3.0
        integral = slot_half * math.sqrt(radius**2 - slot_half**2) + radius**2 * math.asin(slot_half / radius) - 2 * slot_half * (radius - 3)
        keyseat_volume = math.pi * radius**2 * 40 - integral * 24
        self.check_shape("keyseat", (-10, -10, -20, 10, 10, 20), keyseat_volume, tolerance=0.03)
        self.check_shape("parallel-key", (-4, -3.5, -14, 4, 3.5, 14), 28 * 8 * 7)

    def test_flexure_fixtures_match_declared_web_and_beam_volumes(self):
        hinge_volume = 2 * 16 * 24 * 8 + 8 * 24 * 1.2
        self.check_shape("flexure-hinge", (-20, -12, 0, 20, 12, 8), hinge_volume)

        parallel_volume = 2 * 8 * 24 * 6 + 2 * 34 * 1.5 * 6
        self.check_shape("parallel-flexure", (-25, -12, -3, 25, 12, 3), parallel_volume)

        cantilever_volume = 10 * 18 * 8 + 30 * 4 * 1.2
        self.check_shape("cantilever-spring", (-20, -9, 0, 20, 9, 8), cantilever_volume)

    def test_involute_spur_gear_binds_module_teeth_and_standard_diameters(self):
        entry = self.entries["spur-gear"]
        shape, parameters = build(entry)
        self.assertTrue(shape.is_valid)
        self.assertEqual(parameters["teeth"], 20)
        self.assertEqual(parameters["tooth profile points"], 680)
        self.assertAlmostEqual(parameters["pitch diameter"], 40)
        self.assertAlmostEqual(parameters["outside diameter"], 44)
        self.assertAlmostEqual(parameters["root diameter"], 35)
        self.assertAlmostEqual(parameters["base diameter"], 40 * math.cos(math.radians(20)))
        root_annulus = math.pi * (17.5**2 - 4**2) * 10
        outer_blank = math.pi * 22**2 * 10
        self.assertGreater(shape.volume, root_annulus)
        self.assertLess(shape.volume, outer_blank)
        bounds = shape.bounding_box()
        for actual, expected in zip(
            (bounds.min.X, bounds.min.Y, bounds.min.Z, bounds.max.X, bounds.max.Y, bounds.max.Z),
            (-22, -22, 0, 22, 22, 10),
        ):
            self.assertAlmostEqual(actual, expected, delta=0.02)
        with tempfile.TemporaryDirectory(prefix="shapelex-spur-gear-") as temp:
            result = measure_and_export(entry, Path(temp) / "spur-gear")
            mesh = trimesh.load_mesh(Path(temp) / "spur-gear" / "final.stl", force="mesh")
            self.assertTrue(mesh.is_watertight)
            self.assertAlmostEqual(mesh.volume, result["brepVolumeMm3"], delta=result["brepVolumeMm3"] * 0.003)
            self.assertFalse(mesh.contains([[0, 0, 5]])[0], "declared through-bore must remain open")

    def test_rack_tooth_spacing_and_trapezoid_area_match_module(self):
        module, teeth, angle = 2.0, 8, math.radians(20)
        circular_pitch = math.pi * module
        root_width = math.pi * module / 2 + 2 * 1.25 * module * math.tan(angle)
        tip_width = root_width - 2 * 2.25 * module * math.tan(angle)
        tooth_depth = 2.25 * module
        area = 56 * 8 + teeth * (root_width + tip_width) * tooth_depth / 2
        self.check_shape("rack", (-28, 0, 0, 28, 12.5, 10), area * 10, tolerance=0.03)
        shape, parameters = build(self.entries["rack"])
        self.assertAlmostEqual(parameters["circular pitch"], circular_pitch)
        self.assertAlmostEqual(parameters["pitch length"], teeth * circular_pitch)
        self.assertAlmostEqual(parameters["tooth root width"], root_width)
        self.assertAlmostEqual(parameters["tooth tip width"], tip_width)

    def test_bearing_seat_and_pillow_block_bind_fit_envelopes_and_bores(self):
        seat_volume = 50 * 40 * 16 - math.pi * 6**2 * 16 - math.pi * (15**2 - 6**2) * 4
        self.check_shape("bearing-seat", (-25, -20, -8, 25, 20, 8), seat_volume, tolerance=0.03)

        radius, cap_height, housing_length = 12.0, 1.0, 24.0
        overlap_area = radius**2 * math.acos((radius - cap_height) / radius) - (radius - cap_height) * math.sqrt(2 * radius * cap_height - cap_height**2)
        pillow_volume = 50 * 24 * 6 + math.pi * (12**2 - 5**2) * housing_length - overlap_area * housing_length
        self.check_shape("pillow-block", (-25, -12, 0, 25, 12, 29), pillow_volume, tolerance=0.04)

    def test_bushing_and_shaft_collar_are_dimensioned_annular_parts(self):
        bushing_volume = math.pi * (10**2 - 6**2) * 20
        self.check_shape("bushing", (-10, -10, -10, 10, 10, 10), bushing_volume, tolerance=0.03)
        collar_volume = math.pi * (12**2 - 10**2) * 8
        self.check_shape("shaft-collar", (-12, -12, -4, 12, 12, 4), collar_volume, tolerance=0.03)

    def test_teardrop_hole_matches_printable_profile_area(self):
        radius = 8 / 2
        profile_area = radius**2 * (1 + 3 * math.pi / 4)
        plate_volume = 40 * 30 * 10
        self.check_shape("teardrop-hole", (-20, -15, -5, 20, 15, 5), plate_volume - profile_area * 10, tolerance=0.03)

    def test_captive_nut_pocket_matches_hex_and_clearance_volumes(self):
        plate_volume = 40 * 30 * 12
        bore_area = math.pi * (5.5 / 2)**2
        hex_area = math.sqrt(3) / 2 * 10**2
        removed = bore_area * 12 + (hex_area - bore_area) * 4
        self.check_shape("captive-nut-pocket", (-20, -15, -6, 20, 15, 6), plate_volume - removed, tolerance=0.03)

    def test_lightening_and_flanged_holes_match_their_plate_volumes(self):
        lightening_volume = 60 * 40 * 8 - 2 * math.pi * 5**2 * 8
        self.check_shape("lightening-hole", (-30, -20, -4, 30, 20, 4), lightening_volume, tolerance=0.03)
        flanged_volume = 40 * 40 * 3 + math.pi * (6**2 - 3**2) * 2 - math.pi * 3**2 * 3
        self.check_shape("flanged-hole", (-20, -20, -1.5, 20, 20, 3.5), flanged_volume, tolerance=0.03)

    def test_drill_point_and_heat_set_boss_match_analytic_volumes(self):
        tip_depth = 4 / math.tan(math.radians(118 / 2))
        drill_volume = 40 * 40 * 12 - math.pi * 4**2 * 8 - math.pi * 4**2 * tip_depth / 3
        self.check_shape("drill-point", (-20, -20, -6, 20, 20, 6), drill_volume, tolerance=0.03)
        insert_volume = 30 * 30 * 4 + math.pi * 5**2 * 8 - math.pi * 2**2 * 10
        self.check_shape("heat-set-insert-boss", (-15, -15, -2, 15, 15, 10), insert_volume, tolerance=0.03)

    def test_o_ring_and_retaining_ring_grooves_match_annular_cut_volumes(self):
        for entry_id, diameter, width, depth, length in (
            ("o-ring-groove", 20, 2.5, 1.5, 30),
            ("retaining-ring-groove", 16, 1.2, 0.8, 24),
        ):
            radius = diameter / 2
            removed = math.pi * (radius**2 - (radius - depth)**2) * width
            volume = math.pi * radius**2 * length - removed
            self.check_shape(entry_id, (-radius, -radius, -length / 2, radius, radius, length / 2), volume, tolerance=0.03)

    def test_new_features_reject_uncontained_or_overlapping_dimensions(self):
        cases = (
            ("teardrop-hole", "Hole diameter", 22),
            ("captive-nut-pocket", "Across flats", 29),
            ("lightening-hole", "Center spacing", 9),
            ("flanged-hole", "Flange diameter", 5),
            ("drill-point", "Hole diameter", 40),
            ("heat-set-insert-boss", "Pilot diameter", 10),
            ("o-ring-groove", "Groove depth", 10),
            ("retaining-ring-groove", "Groove width", 24),
        )
        for entry_id, label, value in cases:
            entry = dict(self.entries[entry_id])
            entry["sampleDims"] = [{**dim, "value": value if dim["label"] == label else dim["value"]} for dim in entry["sampleDims"]]
            with self.subTest(entry=entry_id), self.assertRaises(ValueError):
                build(entry)

    def test_edge_profile_coupons_match_analytic_bounds_and_volumes(self):
        length, width, height = 40.0, 20.0, 12.0
        radius = 3.0
        eased_radius = 1.0
        rounded_a, rounded_b, rounded_c = length - 2 * eased_radius, width - 2 * eased_radius, height - 2 * eased_radius
        eased_volume = (
            rounded_a * rounded_b * rounded_c
            + 2 * eased_radius * (rounded_a * rounded_b + rounded_b * rounded_c + rounded_c * rounded_a)
            + math.pi * eased_radius**2 * (rounded_a + rounded_b + rounded_c)
            + 4 * math.pi * eased_radius**3 / 3
        )
        self.check_shape("square-edge", (-20, -10, -6, 20, 10, 6), length * width * height)
        self.check_shape("eased-edge", (-20, -10, -6, 20, 10, 6), eased_volume, tolerance=0.03)
        half_bullnose_volume = length * width * height - length * radius**2 * (1 - math.pi / 4)
        self.check_shape("half-bullnose", (-20, -10, -6, 20, 10, 6), half_bullnose_volume, tolerance=0.03)
        cove_volume = length * width * height - length * math.pi * radius**2 / 4
        self.check_shape("cove", (-20, -10, -6, 20, 10, 6), cove_volume, tolerance=0.03)

    def test_edge_profile_builder_rejects_radius_that_exceeds_coupon(self):
        entry = dict(self.entries["eased-edge"])
        entry["sampleDims"] = [dict(dimension) for dimension in entry["sampleDims"]]
        next(dimension for dimension in entry["sampleDims"] if dimension["label"] == "Radius")["value"] = 10
        with self.assertRaisesRegex(ValueError, "edge radius"):
            build(entry)

    def test_lipped_and_waterfall_edges_match_additive_profile_dimensions(self):
        lipped_volume = 40 * 20 * 6 + 40 * 2 * 5
        self.check_shape("lipped-edge", (-20, -10, -3, 20, 10, 8), lipped_volume)
        waterfall_volume = 40 * 20 * 6 + 40 * 6 * 30
        self.check_shape("waterfall-edge", (-20, -10, -27, 20, 16, 3), waterfall_volume)

    def test_mitered_stepped_and_drip_edges_match_section_areas(self):
        base_volume = 40 * 20 * 12
        self.check_shape("mitered-edge", (-20, -10, -6, 20, 10, 6), base_volume - 40 * 2**2 / 2)
        self.check_shape("stepped-edge", (-20, -10, -6, 20, 10, 6), base_volume - 40 * 2 * (2 + 1))
        self.check_shape("drip-edge", (-20, -10, -6, 20, 10, 6), base_volume - 40 * math.pi * 2**2 / 2, tolerance=0.03)

    def test_outside_radius_and_dogbone_corner_features_match_analytic_volume(self):
        width, height, thickness, radius = 60.0, 40.0, 10.0, 3.0
        plate_volume = width * height * thickness
        corner_round_removed = (radius**2 - math.pi * radius**2 / 4) * thickness
        self.check_shape("outside-corner-radius", (-30, -20, -5, 30, 20, 5), plate_volume - corner_round_removed)
        notch_removed = 14 * 10 * thickness
        # The notch clears one quadrant of the circular overcut, leaving the
        # other three quadrants as the visible relief in the remaining stock.
        dogbone_removed = 3 * math.pi * radius**2 * thickness / 4
        self.check_shape("dog-bone-relief", (-30, -20, -5, 30, 20, 5), plate_volume - notch_removed - dogbone_removed, tolerance=0.03)

    def test_inside_and_reverse_corner_radii_match_analytic_volumes(self):
        radius = 3.0
        corner_round = (1 - math.pi / 4) * radius**2
        self.check_shape(
            "inside-corner-radius", (-20, -20, 0, 20, 20, 12),
            40 * 40 * 12 - 20 * 20 * 8 + corner_round * 8,
        )
        self.check_shape(
            "radiused-notch", (-20, -20, 0, 20, 20, 12),
            40 * 40 * 12 - 10 * 10 * 12 + 2 * corner_round * 12,
        )
        self.check_shape(
            "reverse-corner-radius", (-20, -20, 0, 20, 20, 12),
            40 * 40 * 12 - math.pi * radius**2 / 4 * 12,
        )
        for entry_id in ("inside-corner-radius", "radiused-notch", "reverse-corner-radius"):
            changed = {**self.entries[entry_id], "sampleDims": [dict(d) for d in self.entries[entry_id]["sampleDims"]]}
            changed["sampleDims"][0]["value"] = 2.0
            self.assertNotAlmostEqual(build(changed)[0].volume, build(self.entries[entry_id])[0].volume)

    def test_every_currently_published_variant_exports_closed_mesh(self):
        # Every registered default is freshly built. Process isolation permits
        # bounded parallel OCC execution and preserves evidence for all cases,
        # even if an earlier family fails its independent assertions.
        import os,multiprocessing
        from concurrent.futures import ProcessPoolExecutor,as_completed
        from generate import SURFACE_VARIANTS
        chosen=[e for e in self.entries.values() if e['variant'] in SUPPORTED]
        with tempfile.TemporaryDirectory(prefix='shapelex-family-qa-') as temp:
            with ProcessPoolExecutor(max_workers=min(4,os.cpu_count() or 1),mp_context=multiprocessing.get_context('spawn')) as pool:
                futures={pool.submit(export_family_case,e,temp):e for e in chosen}
                for index,future in enumerate(as_completed(futures),1):
                    if index%100==0 or index==len(chosen):print(f"Fresh export checks: {index}/{len(chosen)}",flush=True)
                    entry=futures[future]
                    with self.subTest(entry=entry['id']):
                        record,mesh=future.result()
                        self.assertTrue(record['brepValid'])
                        self.assertTrue(mesh['finite'])
                        self.assertTrue(mesh['winding'])
                        for dimension in entry['sampleDims']:
                            key=dimension['label'].casefold()
                            self.assertIn(key,record['parameters'])
                            self.assertAlmostEqual(float(record['parameters'][key]),float(dimension['value']))
                        for measured,expected in zip(sum(mesh['bounds'],[]),sum(record['brepBoundsMm'],[])):
                            self.assertAlmostEqual(measured,expected,delta=.02)
                        if entry['variant'] in SURFACE_VARIANTS:
                            self.assertEqual(record['geometryKind'],'open-surface')
                            self.assertFalse(mesh['watertight'])
                            self.assertIsNone(record['brepVolumeMm3'])
                            self.assertAlmostEqual(mesh['area'],record['brepSurfaceAreaMm2'],delta=max(.1,record['brepSurfaceAreaMm2']*.03))
                        else:
                            self.assertTrue(mesh['watertight'])
                            tolerance=.005 if entry['variant'] in {'helix','spring','draft-compression-spring','draft-helical-coil'} else .003
                            self.assertAlmostEqual(mesh['volume'],record['brepVolumeMm3'],delta=max(2.,record['brepVolumeMm3']*tolerance))

    def test_surface_vocabulary_uses_exact_open_faces_and_area_checks(self):
        with tempfile.TemporaryDirectory(prefix="shapelex-surfaces-") as temp:
            for entry_id in ("ruled-surface", "helicoid", "paraboloid", "saddle-surface"):
                entry = self.entries[entry_id]
                shape, parameters = build(entry)
                self.assertTrue(shape.is_valid, entry_id)
                self.assertAlmostEqual(shape.volume, 0, delta=1e-8, msg=f"{entry_id} must remain a zero-thickness surface")
                for dimension in entry["sampleDims"]:
                    key = dimension["label"].casefold()
                    self.assertAlmostEqual(parameters[key], dimension["value"], msg=f"{entry_id} parameter binding")
                record = measure_and_export(entry, Path(temp) / entry_id)
                mesh = trimesh.load_mesh(Path(temp) / entry_id / "final.stl", force="mesh")
                self.assertEqual(record["geometryKind"], "open-surface")
                self.assertFalse(record["stlWatertight"])
                self.assertTrue(mesh.is_winding_consistent)
                self.assertTrue(mesh.nondegenerate_faces().all())
                self.assertAlmostEqual(record["brepSurfaceAreaMm2"], shape.area, delta=1e-5)
                self.assertAlmostEqual(record["stlSurfaceAreaMm2"], mesh.area, delta=1e-5)
                for actual, expected in zip(mesh.bounds.flatten(), record["brepBoundsMm"][0] + record["brepBoundsMm"][1]):
                    self.assertAlmostEqual(actual, expected, delta=0.02, msg=f"{entry_id} surface bounds")
                for index in range(len(entry["sampleDims"])):
                    changed = {**entry, "sampleDims": [dict(dim) for dim in entry["sampleDims"]]}
                    changed["sampleDims"][index]["value"] *= 1.2
                    changed_shape, _ = build(changed)
                    self.assertNotAlmostEqual(changed_shape.area, shape.area, delta=1e-5,
                                              msg=f"{entry_id} ignores {entry['sampleDims'][index]['label']}")

    def test_construction_operations_are_dimension_bound_exact_solids(self):
        expected_volumes = {
            "extrusion": 16 * 12 * 40,
            "revolution": math.pi * 3**2 * 24,
            "sweep": math.pi * 3**2 * 18 * math.radians(120),
            "loft": 32 / 3 * (24**2 + 12**2 + 24 * 12),
            "tapered-extrusion": (
                16 * 12 * 36 - math.tan(math.radians(8)) * (16 + 12) * 36**2
                + 4 / 3 * math.tan(math.radians(8))**2 * 36**3
            ),
            "extruded-cut": 40 * 30 * 12 - 12 * 8 * 6,
            "helical-sweep": 4 * math.pi * math.sqrt((2 * math.pi * 12 * 3)**2 + 24**2),
            "shell": 40 * 30 * 24 - 36 * 26 * 22,
            "boolean-union": 2 * 20**3 - 6 * 20**2,
            "boolean-intersection": 6 * 20**2,
            "boolean-subtraction": 20**3 - 6 * 20**2,
            "mirror": 2 * 16**3,
        }
        changed_values = {
            "extrusion": 20, "revolution": 4, "sweep": 8, "loft": 28,
            "tapered-extrusion": 20, "extruded-cut": 44, "helical-sweep": 6, "shell": 44,
            "boolean-union": 22, "boolean-intersection": 22, "boolean-subtraction": 22, "mirror": 18,
        }
        for entry_id, expected_volume in expected_volumes.items():
            with self.subTest(entry=entry_id):
                entry = self.entries[entry_id]
                shape, parameters = build(entry)
                self.assertTrue(shape.is_valid, entry_id)
                self.assertEqual(len(shape.solids()), 2 if entry_id == "mirror" else 1, entry_id)
                self.assertAlmostEqual(shape.volume, expected_volume, delta=max(.02, expected_volume * 1e-6))
                for dim in entry["sampleDims"]:
                    self.assertAlmostEqual(parameters[dim["label"].casefold()], dim["value"])
                changed = {**entry, "sampleDims": [dict(dim) for dim in entry["sampleDims"]]}
                changed["sampleDims"][0]["value"] = changed_values[entry_id]
                changed_shape, _ = build(changed)
                self.assertTrue(changed_shape.is_valid, entry_id)
                self.assertNotAlmostEqual(changed_shape.volume, shape.volume,
                                          msg=f"{entry_id} sample dimension must change its BREP")

    def test_every_measured_model_has_fixed_camera_render_and_anchor_evidence(self):
        manifest = json.loads((ROOT / "pipeline" / "output" / "geometry" / "manifest.json").read_text())
        render_map = {item["id"]: item for item in manifest.get("renders", [])}
        geometry_ids = {item["id"] for item in manifest["entries"]}
        self.assertTrue(set(render_map).issubset(geometry_ids))
        self.assertEqual(len(render_map), manifest["supportedCount"] - manifest["renderPendingCount"])
        self.assertEqual(manifest["renderPendingCount"], 0)
        for entry_id, render in render_map.items():
            base = ROOT / "pipeline" / "output" / "geometry" / entry_id
            image = base / render["image"]
            anchors = json.loads((base / render["anchors"]).read_text())
            for key in ("image", "mask", "lineart", "depth"):
                artifact = base / render[key]
                self.assertTrue(artifact.is_file(), f"{entry_id}: missing {key}")
                self.assertEqual(artifact.read_bytes()[:8], b"\x89PNG\r\n\x1a\n", f"{entry_id}: invalid {key}")
                width, height = struct.unpack(">II", artifact.read_bytes()[16:24])
                self.assertEqual((width, height), (800, 600), f"{entry_id}: wrong {key} resolution")
            self.assertEqual(anchors["units"], "mm")
            self.assertEqual(anchors["camera"]["type"], "ORTHO")
            self.assertEqual(len(anchors["projectedBBoxCornersNormalized"]), 8)
            for point in anchors["projectedBBoxCornersNormalized"].values():
                self.assertTrue(0 <= point["x"] <= 1 and 0 <= point["y"] <= 1, f"{entry_id} projected out of frame")


if __name__ == "__main__":
    unittest.main()
