"""Hidden features must appear in registered sections of the same source mesh."""
import json
from pathlib import Path
import sys
import unittest
import numpy as np
import trimesh
from shapely.geometry import Point, Polygon

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'pipeline/geometry'))
from section_views import section_view
sys.path.insert(0, str(ROOT / 'scripts'))
from section_plate import section_markup


class SectionViewTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        manifest = json.loads((ROOT / 'pipeline/output/geometry/manifest.json').read_text())
        cls.records = {record['id']:record for record in manifest['entries']}

    def section(self,name):
        record = self.records[name]
        mesh = trimesh.load_mesh(ROOT / 'pipeline/output/geometry' / name / 'final.stl', force='mesh')
        return section_view(mesh,record)

    def material_at(self, section, point):
        axes = ['xyz'.index(axis) for axis in section['plotAxes']]
        return sum(Polygon(np.asarray(c['worldMm'])[:, axes]).contains(Point(point))
                   for c in section['contours']) % 2 == 1

    def test_cavity_section_preserves_outer_walls_and_the_enclosed_void(self):
        section = self.section('cavity')
        self.assertEqual(section['normalAxis'],'y')
        self.assertEqual(len(section['contours']),2)
        self.assertTrue(self.material_at(section,(0,1)))
        self.assertFalse(self.material_at(section,(0,6)))
        self.assertTrue(self.material_at(section,(25,6)))
        self.assertTrue(self.material_at(section,(0,11)))

    def test_back_spotface_is_shown_on_the_far_side(self):
        section = self.section('back-spotface')
        self.assertFalse(self.material_at(section,(6,1)))
        self.assertTrue(self.material_at(section,(6,10)))
        self.assertFalse(self.material_at(section,(0,6)))

    def test_sections_show_the_counterbore_step_groove_roof_and_uniform_walls(self):
        for name,inside,outside in (
            ('counterbore',(5,-1),(5,5)),
            ('undercut',(4,11),(4,8)),
            ('core-out',(0,3),(0,8)),
            ('u-groove',(0,8),(0,11)),
        ):
            section = self.section(name)
            self.assertTrue(self.material_at(section,inside),name)
            self.assertFalse(self.material_at(section,outside),name)
            self.assertEqual(section['sourceStlSha256'],self.records[name]['stlSha256'])
            axis = 'xyz'.index(section['normalAxis'])
            for contour in section['contours']:
                points = np.asarray(contour['worldMm'])
                self.assertLess(float(np.abs(points[:,axis] - section['planeCoordinateMm']).max()),1e-5)
                self.assertEqual(len(contour['segmentRoles']),len(points)-1)

    def test_every_published_section_is_registered_and_preserves_closed_material(self):
        count = 0
        for name, record in self.records.items():
            if record['category'] not in {'hole','recess','edge','corner'}:
                continue
            anchors = json.loads((ROOT / 'pipeline/output/geometry' / name / 'render/anchors.json').read_text())
            section = anchors['sectionView']
            self.assertEqual(section['sourceStlSha256'],record['stlSha256'],name)
            for contour in section['contours']:
                self.assertEqual(contour['worldMm'][0],contour['worldMm'][-1],name)
                self.assertEqual(len(contour['segmentRoles']),len(contour['worldMm'])-1,name)
            svg = (ROOT / 'public/plates' / f'{name}.svg').read_text()
            self.assertIn('class="measured-section"',svg,name)
            self.assertIn('data-source-stl-sha256="'+record['stlSha256']+'"',svg,name)
            self.assertIn('fill-rule="evenodd"',svg,name)
            count += 1
        self.assertGreaterEqual(count,82)

    def test_plan_fillet_inset_is_a_mesh_bound_top_view_without_section_hatching(self):
        section=self.section('fillet')
        self.assertEqual(section['kind'],'measured-stl-top-view')
        self.assertEqual(section['normalAxis'],'z')
        self.assertEqual(section['plotAxes'],['x','y'])
        self.assertTrue(any(1 in contour['segmentRoles'] for contour in section['contours']))
        record=self.records['fillet']
        markup=section_markup({'sourceStlSha256':record['stlSha256'],'sectionView':section})
        self.assertIn('TOP VIEW',markup)
        self.assertIn('actual STL outline',markup)
        self.assertNotIn('url(#section-hatch)',markup)

    def test_section_composer_rejects_mismatched_mesh_identity(self):
        with self.assertRaisesRegex(ValueError,'different source meshes'):
            section_markup({'sourceStlSha256':'wrong', 'sectionView':self.section('cavity')})

    def test_dense_thread_sections_are_simplified_for_compact_plate_vectors(self):
        for name in ('fine-pitch-thread','round-thread'):
            anchors=json.loads((ROOT / 'pipeline/output/geometry' / name / 'render/anchors.json').read_text())
            markup=section_markup(anchors)
            self.assertLess(len(markup),20_000,name)
            self.assertIn('class="section-material"',markup,name)
            self.assertIn('class="section-feature"',markup,name)

    def test_native_drawings_preserve_every_required_section(self):
        from render_blender import native_anchors
        for name in ('eye-bolt','parallel-pipe-thread','round-thread','thumb-screw','u-bolt'):
            with self.subTest(name=name):
                record=self.records[name]
                anchors=native_anchors(record,ROOT/'pipeline/output/geometry'/name)
                section=anchors['sectionView']
                self.assertEqual(section['sourceStlSha256'],record['stlSha256'])
                self.assertTrue(section['contours'])
                for contour in section['contours']:
                    self.assertEqual(contour['worldMm'][0],contour['worldMm'][-1])
                self.assertIn('class="section-material"',section_markup(anchors))

    def test_visible_feature_anchors_lie_on_the_actual_first_visible_mesh_surface(self):
        checked = 0
        for name, record in self.records.items():
            anchors = json.loads((ROOT / 'pipeline/output/geometry' / name / 'render/anchors.json').read_text())
            anchor = anchors['namedProjectedAnchors'].get('feature_focus')
            if not anchor:
                continue
            mesh = trimesh.load_mesh(ROOT / 'pipeline/output/geometry' / name / 'final.stl',force='mesh')
            point = np.asarray(anchor['worldMm'])
            toward = np.asarray(anchors['camera']['direction'],dtype=float)
            toward /= np.linalg.norm(toward)
            distance = np.max(mesh.extents)*4
            locations, _, _ = mesh.ray.intersects_location([point+toward*distance],[-toward])
            self.assertGreater(len(locations),0,name)
            nearest = locations[np.argmin(np.linalg.norm(locations-(point+toward*distance),axis=1))]
            self.assertLess(float(np.linalg.norm(nearest-point)),2e-4,name)
            checked += 1
        self.assertGreater(checked,100)

    def test_measured_flat_shapes_use_principal_view_and_only_in_plane_dimensions(self):
        for name,record in self.records.items():
            if record['category'] not in {'shape-2d','section'}:
                continue
            anchors = json.loads((ROOT / 'pipeline/output/geometry' / name / 'render/anchors.json').read_text())
            self.assertEqual(anchors['camera']['direction'],[0,0,1],name)
            self.assertEqual(set(anchors['projectedBoundingDimensions']),{'x','y'},name)
