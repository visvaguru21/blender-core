"""A continuous inclined face must not acquire invented thick edge bands."""
from pathlib import Path
import sys
import unittest
import numpy as np
from PIL import Image, ImageFilter
import trimesh

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT / 'pipeline/geometry'))
from render_passes import auxiliary_images,rasterize


class SurfaceLineArtTests(unittest.TestCase):
    def test_steep_continuous_plane_remains_clear_inside_its_boundary(self):
        mesh = trimesh.creation.box(extents=(20,80,80))
        anchors = {'camera':{'direction':[.03,-.001,1], 'resolution':[800,600], 'orthoScaleMm':125}}
        _,lineart,mask = auxiliary_images(mesh,anchors)
        depth,normals,_ = rasterize(mesh,anchors,(1600,1200))
        blocks = depth.reshape(600,2,800,2).transpose(0,2,1,3).reshape(600,800,4)
        nearest = np.argmin(blocks,axis=-1)
        normal_blocks = normals.reshape(600,2,800,2,3).transpose(0,2,1,3,4).reshape(600,800,4,3)
        visible_normals = np.take_along_axis(normal_blocks,nearest[...,None,None],axis=-2)[...,0,:]
        plane_pixels = mask & (visible_normals[:,:,0] > .99)
        # Exclude genuine silhouette and crease boundaries by four pixels.
        interior = np.asarray(Image.fromarray(plane_pixels.astype(np.uint8)*255).filter(ImageFilter.MinFilter(9))) > 0
        self.assertGreater(int(interior.sum()),500)
        self.assertEqual(int(np.count_nonzero((np.asarray(lineart)<100)&interior)),0,
                         'Depth changes along one flat face must not become outline ink')
