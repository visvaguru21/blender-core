from __future__ import annotations

import base64
from pathlib import Path

import trimesh

from blender_core.user_model_backend import UserModelBackend


def _upload(backend: UserModelBackend, tmp_path: Path):
    source = tmp_path / "source.stl"
    trimesh.creation.box(extents=[20, 20, 20]).export(source)
    return backend.dispatch(
        "upload",
        {
            "filename": "user-box.stl",
            "data_base64": base64.b64encode(source.read_bytes()).decode("ascii"),
            "scale_to_mm": 1,
        },
    )


def _request(built, instruction="Move this surface"):
    scene = built["scene"]
    obj = scene["objects"][0]
    return {
        "task_id": built["task_id"],
        "revision": scene["revision"],
        "instruction": instruction,
        "operation": {"type": "surface_offset", "distance_mm": -1},
        "selection": {
            "type": "surface",
            "coordinate_space": "USER_MODEL_COORDINATES_MM_Z_UP",
            "object_id": obj["id"],
            "triangle_index": 0,
            "barycentric": [1 / 3, 1 / 3, 1 / 3],
            "radius_mm": 20,
        },
    }


def test_upload_comment_plan_apply_accept_preserves_original(tmp_path):
    backend = UserModelBackend(tmp_path / "artifacts")
    built = _upload(backend, tmp_path)
    task_dir = backend._task_dir(built["task_id"])
    original_bytes = (task_dir / "original.stl").read_bytes()
    assert built["scene"]["capabilities"]["user_model_upload"] is True
    assert built["scene"]["objects"][0]["editable"] is True

    request = _request(built)
    commented = backend.dispatch("comment", request)
    assert commented["annotation"]["kind"] == "spatial_comment"
    planned = backend.dispatch("plan", request)
    assert planned["affected_vertices"]
    preview = backend.dispatch(
        "apply",
        {
            "task_id": built["task_id"],
            "revision": built["scene"]["revision"],
            "plan_id": planned["plan_id"],
            "confirm": True,
        },
    )
    assert preview["scene"]["pending"]
    accepted = backend.dispatch(
        "accept",
        {"task_id": built["task_id"], "revision": preview["scene"]["revision"]},
    )
    assert accepted["scene"]["pending"] is None
    assert (task_dir / "original.stl").read_bytes() == original_bytes
    assert (task_dir / "model.stl").read_bytes() != original_bytes


def test_user_model_stale_revision_and_undo(tmp_path):
    backend = UserModelBackend(tmp_path / "artifacts")
    built = _upload(backend, tmp_path)
    request = _request(built)
    planned = backend.dispatch("plan", request)
    preview = backend.dispatch(
        "apply",
        {
            "task_id": built["task_id"],
            "revision": built["scene"]["revision"],
            "plan_id": planned["plan_id"],
            "confirm": True,
        },
    )
    restored = backend.dispatch(
        "undo",
        {"task_id": built["task_id"], "revision": preview["scene"]["revision"]},
    )
    assert restored["scene"]["revision"] == built["scene"]["revision"]
    assert restored["scene"]["pending"] is None

