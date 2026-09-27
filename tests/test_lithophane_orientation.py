"""The relief face must preserve the source photograph's reading direction."""

import io
import math
import xml.etree.ElementTree as ET
import zipfile

import numpy as np
from PIL import Image
import pytest
import trimesh

from blender_core.lithophane.mesh_engine import (
    generate_curved_arc_mesh,
    generate_flat_mesh,
)
from blender_core.lithophane.spec import LithophaneSpec, MountType, ShapeType
from blender_core.runtime.web_api import generate_lithophane_job


def _relief_as_seen_from_front(mesh, shape):
    """Measure geometry in viewing order, independently of stored vertex order.

    With Z up and the relief facing +Y, screen-left is +X. For an arc,
    angular position avoids confusing a thickness change with image position.
    """
    vertices = np.asarray(mesh.vertices)
    if shape == ShapeType.FLAT:
        depth = vertices[:, 1]
        horizontal = vertices[:, 0]
        datum = float(depth.min())
    else:
        depth = np.hypot(vertices[:, 0], vertices[:, 1])
        horizontal = np.arctan2(vertices[:, 0], vertices[:, 1])
        # The constant-radius back is separated from the relief by >= 0.8 mm.
        # Median tolerates the independent coordinate rounding in a 3MF file.
        datum = float(np.median(depth[depth < depth.min() + 0.4]))

    front = vertices[depth > datum + 0.4]
    front_depth = depth[depth > datum + 0.4] - datum
    front_horizontal = horizontal[depth > datum + 0.4]
    rows = []
    for z in np.unique(front[:, 2])[::-1]:
        at_height = np.isclose(front[:, 2], z, atol=1e-6, rtol=0)
        left_to_right = np.argsort(front_horizontal[at_height])[::-1]
        rows.append(front_depth[at_height][left_to_right])
    return np.asarray(rows)


def _assert_closed_panel(mesh):
    assert np.isfinite(mesh.vertices).all()
    assert mesh.is_watertight
    assert mesh.is_winding_consistent
    assert mesh.volume > 0
    assert mesh.euler_number == 2
    assert (mesh.area_faces > 1e-10).all()


def _reload_export(path):
    if path.suffix == ".stl":
        return trimesh.load(path, force="mesh")

    # Read the published 3MF using stdlib XML: trimesh's 3MF loader requires
    # optional graph libraries that are not part of this project's test setup.
    with zipfile.ZipFile(path) as package:
        root = ET.fromstring(package.read("3D/3dmodel.model"))
    ns = {"m": "http://schemas.microsoft.com/3dmanufacturing/core/2015/02"}
    assert root.attrib["unit"] == "millimeter"
    items = root.findall("m:build/m:item", ns)
    assert len(items) == 1
    assert "transform" not in items[0].attrib
    object_id = items[0].attrib["objectid"]
    mesh = root.find(f"m:resources/m:object[@id='{object_id}']/m:mesh", ns)
    assert mesh is not None
    vertices = [[float(v.attrib[axis]) for axis in ("x", "y", "z")]
                for v in mesh.findall("m:vertices/m:vertex", ns)]
    faces = [[int(f.attrib[index]) for index in ("v1", "v2", "v3")]
             for f in mesh.findall("m:triangles/m:triangle", ns)]
    return trimesh.Trimesh(vertices=vertices, faces=faces)


@pytest.mark.parametrize("shape", [ShapeType.FLAT, ShapeType.CURVED_ARC])
@pytest.mark.parametrize("mount", [MountType.NONE, MountType.FRAME_BORDER])
def test_source_rows_and_columns_are_preserved_on_relief_face(shape, mount):
    # Distinct, asymmetric, non-square samples catch mirrors, rotations and
    # transposes, while the middle samples also catch an edge-only correction.
    source = np.array([
        [0.80, 1.30, 2.10, 0.95, 1.80],
        [1.05, 2.40, 1.45, 1.90, 1.15],
        [2.20, 1.60, 0.85, 1.70, 2.00],
    ], dtype=np.float32)
    original = source.copy()
    spec = LithophaneSpec(
        shape=shape,
        width_mm=20.0,
        height_mm=10.0,
        pitch_mm=2.0,
        min_thickness_mm=0.8,
        max_thickness_mm=2.4,
        arc_angle_deg=90.0,
        mount_type=mount,
        border_width_mm=2.0 if mount == MountType.FRAME_BORDER else 0.0,
        frame_thickness_mm=3.0,
    )
    spec.validate()
    generate = generate_flat_mesh if shape == ShapeType.FLAT else generate_curved_arc_mesh
    vertices, faces = generate(source, spec)
    mesh = trimesh.Trimesh(vertices=vertices, faces=faces)

    np.testing.assert_array_equal(source, original)
    _assert_closed_panel(mesh)
    framed = mount == MountType.FRAME_BORDER
    width = 24.0 if framed else 20.0
    height = 14.0 if framed else 10.0
    np.testing.assert_allclose(mesh.bounds[:, 2], [0.0, height], atol=1e-8)
    if shape == ShapeType.FLAT:
        np.testing.assert_allclose(mesh.bounds[:, 0], [0.0, width], atol=1e-8)
        assert mesh.bounds[0, 1] == 0.0
    else:
        measured_radius = np.hypot(mesh.vertices[:, 0], mesh.vertices[:, 1]).min()
        assert measured_radius == pytest.approx(width / math.radians(90.0))
        angles = np.arctan2(mesh.vertices[:, 0], mesh.vertices[:, 1])
        np.testing.assert_allclose([angles.min(), angles.max()], [-math.pi / 4, math.pi / 4])

    expected = np.pad(source, 1, constant_values=3.0) if framed else source
    np.testing.assert_allclose(_relief_as_seen_from_front(mesh, shape), expected, atol=1e-7)


@pytest.mark.parametrize("shape", [ShapeType.FLAT, ShapeType.CURVED_ARC])
@pytest.mark.parametrize("export_key", ["stl_path", "threemf_path"])
def test_image_job_exports_preserve_asymmetric_photo_orientation(tmp_path, shape, export_key):
    # Match the sampling grid exactly, eliminating crop/resampling ambiguity.
    # Each quadrant has a different luminance, including black and white.
    source = np.empty((11, 21), dtype=np.uint8)
    source[:6, :11] = 0
    source[:6, 11:] = 255
    source[6:, :11] = 96
    source[6:, 11:] = 192
    image_bytes = io.BytesIO()
    Image.fromarray(source).save(image_bytes, format="PNG")
    spec = {
        "shape": shape.value,
        "width_mm": 20.0,
        "height_mm": 10.0,
        "pitch_mm": 1.0,
        "arc_angle_deg": 90.0,
        "min_thickness_mm": 0.8,
        "max_thickness_mm": 2.4,
        "mount_type": "frame_border",
        "border_width_mm": 2.0,
        "frame_thickness_mm": 3.0,
    }
    result = generate_lithophane_job(image_bytes.getvalue(), spec, tmp_path)
    assert result["status"] == "COMPLETED"
    export_path = tmp_path / result[export_key]
    mesh = _reload_export(export_path)
    _assert_closed_panel(mesh)

    normalized_path = export_path.parent / "normalized_image.png"
    with Image.open(normalized_path) as normalized:
        np.testing.assert_array_equal(np.asarray(normalized.convert("L")), source)

    relief = _relief_as_seen_from_front(mesh, shape)
    assert relief.shape == (15, 25)
    np.testing.assert_allclose(relief[[0, -1]], 3.0, atol=1e-4)
    np.testing.assert_allclose(relief[:, [0, -1]], 3.0, atol=1e-4)
    photo_relief = relief[2:-2, 2:-2]
    top_left, top_right = photo_relief[2, 4], photo_relief[2, 16]
    bottom_left, bottom_right = photo_relief[8, 4], photo_relief[8, 16]
    assert top_left == pytest.approx(2.4, abs=1e-4)
    assert top_right == pytest.approx(0.8, abs=1e-4)
    assert top_left > bottom_left > bottom_right > top_right
