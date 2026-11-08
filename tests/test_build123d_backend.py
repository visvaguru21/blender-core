from __future__ import annotations

import pytest

build123d = pytest.importorskip("build123d")

from blender_core.build123d_backend import Build123dBackend


def test_build123d_box_round_trip_and_spatial_comment(tmp_path):
    backend = Build123dBackend(tmp_path / "artifacts")
    built = backend.dispatch(
        "build",
        {
            "technique": "box",
            "dimensions_mm": [20, 30, 40],
            "description": "Test box",
        },
    )
    scene = built["scene"]
    obj = scene["objects"][0]
    assert built["artifact"]["bytes"] > 0
    assert built["artifact"]["sha256"]
    assert obj["id"].startswith("build123d:")
    assert len(obj["vertices"]) == 8
    assert len(obj["triangles"]) == 12
    assert scene["capabilities"]["direct_mesh_edit"] is False

    commented = backend.dispatch(
        "comment",
        {
            "task_id": built["task_id"],
            "revision": scene["revision"],
            "instruction": "Make this region thicker while preserving the outer dimensions",
            "selection": {
                "type": "surface",
                "coordinate_space": "BUILD123D_WORLD_MM_Z_UP",
                "object_id": obj["id"],
                "triangle_index": 0,
                "barycentric": [1 / 3, 1 / 3, 1 / 3],
                "radius_mm": 50,
            },
        },
    )
    assert commented["annotation"]["kind"] == "spatial_comment"
    assert commented["annotation"]["selection"]["point_mm"]
    restored = backend.dispatch("snapshot", {"task_id": built["task_id"]})
    assert len(restored["scene"]["annotations"]) == 1


def test_build123d_rejects_ambiguous_dimensions(tmp_path):
    backend = Build123dBackend(tmp_path / "artifacts")
    with pytest.raises(ValueError, match="equal X/Y diameters"):
        backend.dispatch(
            "build",
            {"technique": "cylinder", "dimensions_mm": [20, 30, 40]},
        )


def test_build123d_rejects_stale_comment_revision(tmp_path):
    backend = Build123dBackend(tmp_path / "artifacts")
    built = backend.dispatch(
        "build", {"technique": "sphere", "dimensions_mm": [20, 20, 20]}
    )
    with pytest.raises(ValueError, match="Stale build123d artifact revision"):
        backend.dispatch(
            "comment",
            {
                "task_id": built["task_id"],
                "revision": "stale",
                "instruction": "Change this",
                "selection": {},
            },
        )


def test_build123d_rejects_tampered_artifact(tmp_path):
    backend = Build123dBackend(tmp_path / "artifacts")
    built = backend.dispatch(
        "build", {"technique": "box", "dimensions_mm": [10, 10, 10]}
    )
    artifact = backend._task_dir(built["task_id"]) / "model.stl"
    artifact.write_bytes(artifact.read_bytes() + b"tamper")
    with pytest.raises(ValueError, match="artifact bytes changed"):
        backend.dispatch("snapshot", {"task_id": built["task_id"]})


@pytest.mark.parametrize("diameter", [0.001, 0.5, 5.0, 18.0, 100.0, 1_000_000.0])
def test_sphere_export_is_closed_and_dimensionally_accurate(tmp_path, diameter):
    import hashlib
    import math
    import numpy as np
    import trimesh

    backend = Build123dBackend(tmp_path / "artifacts")
    built = backend.dispatch("build", {"technique": "sphere", "dimensions_mm": [diameter] * 3})
    artifact = backend._task_dir(built["task_id"]) / "model.stl"
    raw = trimesh.load_mesh(artifact, process=False)
    mesh = trimesh.load_mesh(artifact, process=True)
    assert hashlib.sha256(artifact.read_bytes()).hexdigest() == built["artifact"]["sha256"]
    assert len(raw.faces) > 0 and np.isfinite(raw.vertices).all()
    assert np.all(raw.area_faces > 0), "export must not contain zero-area faces"
    assert mesh.is_watertight and mesh.is_winding_consistent
    assert len(mesh.split(only_watertight=False)) == 1
    assert mesh.volume > 0
    np.testing.assert_allclose(mesh.extents, [diameter] * 3, atol=max(1e-6, diameter * 0.005), rtol=0)
    radii = np.linalg.norm(mesh.vertices, axis=1)
    np.testing.assert_allclose(radii, diameter / 2, atol=max(1e-8, diameter * 1e-6), rtol=0)
    assert mesh.volume == pytest.approx(4 / 3 * math.pi * (diameter / 2) ** 3, rel=0.01)
    assert built["artifact"]["watertight"] is True
    assert built["artifact"]["topology_status"] == "PASS"


def test_sphere_cleanup_preserves_noncollapsed_triangles(tmp_path):
    import struct
    from collections import Counter
    from build123d import Sphere, export_stl

    stl = tmp_path / "sphere.stl"
    export_stl(Sphere(9), str(stl))
    before = stl.read_bytes()
    records = [before[index:index + 50] for index in range(84, len(before), 50)]
    kept = []
    for record in records:
        xyz = struct.unpack_from("<9f", record, 12)
        a, b, c = xyz[:3], xyz[3:6], xyz[6:]
        if a != b and b != c and a != c:
            kept.append(record)
    assert len(kept) < len(records), "fixture must exercise collapsed pole triangles"
    Build123dBackend._remove_collapsed_sphere_triangles(stl)
    after = stl.read_bytes()
    assert after[:80] == before[:80]
    assert struct.unpack_from("<I", after, 80)[0] == len(kept)
    assert Counter(after[index:index + 50] for index in range(84, len(after), 50)) == Counter(kept)


def test_sphere_cleanup_rejects_truncated_stl(tmp_path):
    invalid = tmp_path / "invalid.stl"
    invalid.write_bytes(b"broken")
    with pytest.raises(ValueError, match="truncated"):
        Build123dBackend._remove_collapsed_sphere_triangles(invalid)
