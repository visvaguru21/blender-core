"""Material membership is checked on the actual exported geometry."""
import json
from pathlib import Path
import sys
import unittest
import numpy as np
import trimesh

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'pipeline/geometry'))
from material_roles import BASE, FEATURE, SECOND, FLAT, PALETTE, face_roles, visible_surface_points, shade_surface


class MaterialRoleTests(unittest.TestCase):
    def test_flat_depth_is_accepted_only_for_principal_section_views(self):
        from render_passes import check_auxiliary_content
        check_auxiliary_content({'id':'section', 'category':'section'}, 2, .02)
        check_auxiliary_content({'id':'solid', 'category':'solid'}, 256, .02)
        for category, levels, ink in (('solid',2,.02), ('section',1,.02), ('section',2,0), ('solid',256,0)):
            with self.subTest(category=category, levels=levels, ink=ink), self.assertRaises(ValueError):
                check_auxiliary_content({'id':'bad', 'category':category}, levels, ink)

    def test_flat_sections_keep_the_required_pale_orange_fill(self):
        colors, roles, _ = shade_surface({'id':'section', 'category':'section'},
                                        np.array([[0,0,1], [1,0,1]]), np.array([[0,0,1], [0,0,-1]]),
                                        np.array([[-1,-1,0], [1,1,1]]))
        self.assertTrue(np.all(roles == FLAT))
        self.assertTrue(np.all(colors == (255,227,207)))

    def test_inverse_projection_lands_on_the_actual_cube_surfaces(self):
        from render_cpu import make_anchors
        from render_passes import rasterize
        mesh = trimesh.creation.box(extents=(12, 18, 24))
        anchors = make_anchors(mesh)
        width, height = anchors['camera']['resolution']
        high_depth, _, _ = rasterize(mesh, anchors, (width * 2, height * 2))
        blocks = high_depth.reshape(height, 2, width, 2).transpose(0, 2, 1, 3).reshape(height, width, 4)
        nearest = np.argmin(blocks, axis=-1)
        depth = np.take_along_axis(blocks, nearest[..., None], axis=-1)[..., 0]
        points = visible_surface_points(depth, nearest, anchors, mesh.bounds)
        self.assertGreater(len(points), 10000)
        distances = np.minimum(np.abs(points - mesh.bounds[0]), np.abs(points - mesh.bounds[1])).min(axis=1)
        self.assertLess(float(distances.max()), 1e-4)
        roles, _ = face_roles({'id':'stock', 'category':'hole'}, points, mesh.bounds)
        self.assertTrue(np.all(roles == BASE), 'an uncut stock block must not invent an orange cut')

    def test_plan_palette_and_named_surface_membership(self):
        self.assertEqual(PALETTE, ((201,205,210),(255,122,26),(124,156,191),(255,227,207)))
        manifest = json.loads((ROOT / 'pipeline/output/geometry/manifest.json').read_text())
        records = {record['id']:record for record in manifest['entries']}
        for name in ('sphere', 'tetrahedron', 'equal-angle', 'counterbore', 'arc-slot', 'bezel', 'boss', 'elephant-foot-compensation', 'dovetail-joint', 'rack-and-pinion', 'inside-corner-radius', 'radiused-notch', 'reverse-corner-radius', 'ruled-surface', 'helicoid', 'paraboloid', 'saddle-surface'):
            record = records[name]
            mesh = trimesh.load_mesh(ROOT / 'pipeline/output/geometry' / name / 'final.stl', force='mesh')
            points = mesh.triangles_center
            roles, method = face_roles(record, points, mesh.bounds)
            self.assertEqual(len(roles), len(mesh.faces))
            self.assertTrue(method)
            if name in {'sphere', 'tetrahedron'}:
                self.assertTrue(np.all(roles == FEATURE))
            elif name in {'ruled-surface', 'helicoid', 'paraboloid', 'saddle-surface'}:
                self.assertTrue(np.all(roles == FEATURE))
            elif name == 'equal-angle':
                self.assertTrue(np.all(roles == FLAT))
            else:
                self.assertTrue(np.any(roles == FEATURE), name)
                self.assertTrue(np.any(roles == BASE), name)
                if name == 'bezel':
                    self.assertTrue(np.all(points[roles == FEATURE, 2] > 8))
                if name == 'boss':
                    self.assertTrue(np.all(points[roles == FEATURE, 2] > 4))
                if name == 'elephant-foot-compensation':
                    self.assertTrue(np.all(points[roles == FEATURE, 2] > 9.79))
                if name == 'dovetail-joint':
                    self.assertTrue(np.any(roles == SECOND))
                    self.assertTrue(np.any(points[roles == BASE, 0] < 0))
                    self.assertTrue(np.all(points[roles == FEATURE, 0] <= 12.01))
                if name == 'rack-and-pinion':
                    self.assertTrue(np.any(roles == BASE))
                    self.assertTrue(np.any(roles == SECOND))
                    self.assertTrue(np.any(roles == FEATURE))
                if name in {'counterbore', 'arc-slot'}:
                    for axis in range(3):
                        self.assertTrue(np.all(points[roles == FEATURE, axis] > mesh.bounds[0, axis] + 1e-4))
                        self.assertTrue(np.all(points[roles == FEATURE, axis] < mesh.bounds[1, axis] - 1e-4))
