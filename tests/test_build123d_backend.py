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
