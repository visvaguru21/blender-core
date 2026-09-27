"""Task-owned upload and spatial editing backend for user mesh files.

This path deliberately accepts mesh data only. It never executes an uploaded
file as code and keeps the original bytes beside a normalized working STL.
Imported coordinates are interpreted as millimetres after the explicit
``scale_to_mm`` multiplier supplied by the UI.
"""

from __future__ import annotations

import base64
import hashlib
import json
import math
import os
import re
import uuid
from pathlib import Path
from typing import Any

import numpy as np


TASK_ID = re.compile(r"^[0-9a-f]{32}$")
ALLOWED_EXTENSIONS = {".stl", ".obj", ".ply", ".off"}
MAX_SOURCE_BYTES = int(
    os.environ.get("BLENDER_CORE_MAX_UPLOAD_BYTES", str(128 * 1024 * 1024))
)
MAX_VERTICES = 500_000
MAX_TRIANGLES = 1_000_000


class UserModelBackend:
    """Persist and edit one uploaded mesh without mutating the source file."""

    def __init__(self, artifacts_root: Path):
        self.root = Path(artifacts_root).resolve() / "user_models"
        self.root.mkdir(parents=True, exist_ok=True)

    def dispatch(self, action: str, request: dict[str, Any]) -> dict[str, Any]:
        if action == "upload":
            return self.upload(request)
        if action == "snapshot":
            return self.snapshot(request)
        if action == "comment":
            return self.comment(request)
        if action == "plan":
            return self.plan(request)
        if action == "apply":
            return self.apply(request)
        if action == "accept":
            return self.accept(request)
        if action == "undo":
            return self.undo(request)
        raise ValueError(f"Unsupported user model action: {action}")

    def upload(self, request: dict[str, Any]) -> dict[str, Any]:
        filename = str(request.get("filename", "model.stl")).strip() or "model.stl"
        suffix = Path(filename).suffix.lower()
        if suffix not in ALLOWED_EXTENSIONS:
            raise ValueError("Supported uploads are STL, OBJ, PLY, and OFF")
        encoded = request.get("data_base64")
        if not isinstance(encoded, str) or not encoded:
            raise ValueError("Upload is missing data_base64")
        if "," in encoded and encoded.startswith("data:"):
            encoded = encoded.split(",", 1)[1]
        try:
            source = base64.b64decode(encoded, validate=True)
        except (ValueError, TypeError) as exc:
            raise ValueError("Upload data_base64 is invalid") from exc
        if not source:
            raise ValueError("Uploaded model is empty")
        if len(source) > MAX_SOURCE_BYTES:
            raise ValueError(f"Uploaded model exceeds {MAX_SOURCE_BYTES // (1024 * 1024)} MB")
        try:
            scale_to_mm = float(request.get("scale_to_mm", 1.0))
        except (TypeError, ValueError) as exc:
            raise ValueError("scale_to_mm must be a finite positive number") from exc
        if not math.isfinite(scale_to_mm) or scale_to_mm <= 0:
            raise ValueError("scale_to_mm must be a finite positive number")

        task_id = uuid.uuid4().hex
        task_dir = self.root / task_id
        task_dir.mkdir(parents=True, exist_ok=False)
        original = task_dir / f"original{suffix}"
        original.write_bytes(source)
        try:
            mesh = self._load_mesh(original)
            mesh.vertices *= scale_to_mm
            self._validate_mesh(mesh)
        except Exception:
            # The task directory contains only this upload and is safe to remove
            # when parsing fails; no pre-existing user data is touched.
            for child in task_dir.iterdir():
                child.unlink(missing_ok=True)
            task_dir.rmdir()
            raise

        model_path = task_dir / "model.stl"
        self._export(mesh, model_path)
        state = {
            "task_id": task_id,
            "source_filename": Path(filename).name,
            "source_sha256": hashlib.sha256(source).hexdigest(),
            "scale_to_mm": scale_to_mm,
            "revision": self._mesh_revision(mesh),
            "annotations": [],
            "history": [],
            "pending": None,
            "plan": None,
        }
        self._save_state(task_dir, state)
        return self._response(task_dir, state, mesh)

    def snapshot(self, request: dict[str, Any]) -> dict[str, Any]:
        task_dir, state, mesh = self._load_task(request)
        return self._response(task_dir, state, mesh)

    def comment(self, request: dict[str, Any]) -> dict[str, Any]:
        task_dir, state, mesh = self._load_task(request)
        self._assert_revision(request, state)
        instruction = str(request.get("instruction", "")).strip()
        if not instruction:
            raise ValueError("instruction is required")
        selection = self._selection(mesh, request.get("selection"), state["task_id"])
        annotation = {
            "id": uuid.uuid4().hex,
            "kind": "spatial_comment",
            "revision": state["revision"],
            "instruction": instruction,
            "target": {"object_name": "Uploaded user model"},
            "selection": selection,
        }
        state["annotations"].append(annotation)
        self._save_state(task_dir, state)
        return {**self._response(task_dir, state, mesh), "annotation": annotation}

    def plan(self, request: dict[str, Any]) -> dict[str, Any]:
        task_dir, state, mesh = self._load_task(request)
        self._assert_revision(request, state)
        instruction = str(request.get("instruction", "")).strip()
        if not instruction:
            raise ValueError("instruction is required")
        operation = request.get("operation") or {}
        if operation.get("type") != "surface_offset":
            raise ValueError("Only surface_offset is supported for uploaded models")
        try:
            distance = float(operation.get("distance_mm"))
            radius = float((request.get("selection") or {}).get("radius_mm"))
        except (TypeError, ValueError) as exc:
            raise ValueError("distance_mm and radius_mm must be numbers") from exc
        if not math.isfinite(distance) or not math.isfinite(radius) or radius <= 0:
            raise ValueError("distance_mm must be finite and radius_mm must be positive")
        selection = self._selection(mesh, request.get("selection"), state["task_id"])
        point = np.asarray(selection["point_mm"], dtype=np.float64)
        distances = np.linalg.norm(np.asarray(mesh.vertices) - point, axis=1)
        affected = np.flatnonzero(distances <= radius).tolist()
        if not affected:
            raise ValueError("No vertices fall inside the selected radius; increase it")
        protected = [i for i in range(len(mesh.vertices)) if i not in set(affected)]
        normalized_request = {
            "task_id": state["task_id"],
            "revision": state["revision"],
            "instruction": instruction,
            "operation": {"type": "surface_offset", "distance_mm": distance},
            "selection": {**selection, "radius_mm": radius},
        }
        plan = {
            "plan_id": uuid.uuid4().hex,
            "object_id": f"user-model:{state['task_id']}:model",
            "request": normalized_request,
            "description": f"Offset {len(affected)} selected vertices by {distance:g} mm",
            "affected_vertices": affected,
            "protected_vertices": protected,
            "broad_change": len(affected) > len(mesh.vertices) / 2,
            "assumptions": [
                "The uploaded mesh coordinates are interpreted as millimetres.",
                "The selected region is displaced along the mesh vertex normals with quadratic falloff.",
                "The original upload remains unchanged until an accepted edit is exported.",
            ],
        }
        state["plan"] = plan
        self._save_state(task_dir, state)
        return plan

    def apply(self, request: dict[str, Any]) -> dict[str, Any]:
        task_dir, state, mesh = self._load_task(request)
        self._assert_revision(request, state)
        if state.get("pending"):
            raise ValueError("A spatial edit is already pending review")
        plan = state.get("plan")
        if not plan or plan.get("plan_id") != request.get("plan_id"):
            raise ValueError("Plan is missing or stale; generate a new plan")
        if not request.get("confirm"):
            raise ValueError("confirm is required to create the reversible preview")
        if plan.get("broad_change") and not request.get("confirm_broad"):
            raise ValueError("confirm_broad is required for a broad edit")
        preview = self._deform(mesh, plan)
        self._validate_mesh(preview)
        preview_path = task_dir / "preview.stl"
        self._export(preview, preview_path)
        preview_revision = self._mesh_revision(preview)
        pending = {
            "id": uuid.uuid4().hex,
            "status": "Review reversible spatial edit",
            "base_revision": state["revision"],
            "preview_revision": preview_revision,
            "plan": plan,
            "validation": {
                "vertex_count": "PASS",
                "triangle_count": "PASS",
                "finite_coordinates": "PASS",
                "selected_region_changed": "PASS"
                if not np.array_equal(mesh.vertices, preview.vertices)
                else "FAIL",
            },
            "stop_reason": "Review the spatial edit before accepting it.",
        }
        state["pending"] = pending
        state["plan"] = None
        state["revision"] = preview_revision
        self._save_state(task_dir, state)
        return self._response(task_dir, state, preview)

    def accept(self, request: dict[str, Any]) -> dict[str, Any]:
        task_dir, state, mesh = self._load_task(request)
        self._assert_revision(request, state)
        pending = state.get("pending")
        if not pending:
            raise ValueError("No spatial edit is pending")
        preview_path = task_dir / "preview.stl"
        model_path = task_dir / "model.stl"
        os.replace(preview_path, model_path)
        state["history"].append(
            {
                "id": pending["id"],
                "status": "accepted",
                "plan": pending["plan"],
                "validation": pending["validation"],
            }
        )
        state["pending"] = None
        self._save_state(task_dir, state)
        return self._response(task_dir, state, self._load_mesh(model_path))

    def undo(self, request: dict[str, Any]) -> dict[str, Any]:
        task_dir, state, mesh = self._load_task(request)
        self._assert_revision(request, state)
        pending = state.get("pending")
        if not pending:
            raise ValueError("No spatial edit is pending")
        (task_dir / "preview.stl").unlink(missing_ok=True)
        state["revision"] = pending["base_revision"]
        state["pending"] = None
        self._save_state(task_dir, state)
        return self._response(task_dir, state, self._load_mesh(task_dir / "model.stl"))

    def _task_dir(self, task_id: str) -> Path:
        if not isinstance(task_id, str) or not TASK_ID.fullmatch(task_id):
            raise ValueError("Invalid user model task id")
        task_dir = (self.root / task_id).resolve()
        if self.root not in task_dir.parents:
            raise ValueError("User model task path escapes artifact root")
        if not task_dir.is_dir():
            raise ValueError("User model task was not found")
        return task_dir

    def _load_task(self, request: dict[str, Any]):
        task_dir = self._task_dir(request.get("task_id"))
        try:
            state = json.loads((task_dir / "state.json").read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            raise ValueError("User model state is unreadable") from exc
        path = task_dir / ("preview.stl" if state.get("pending") else "model.stl")
        if not path.is_file():
            raise ValueError("User model artifact is missing")
        mesh = self._load_mesh(path)
        if self._mesh_revision(mesh) != state.get("revision"):
            raise ValueError("User model artifact changed; re-upload the original")
        return task_dir, state, mesh

    def _assert_revision(self, request: dict[str, Any], state: dict[str, Any]) -> None:
        if request.get("revision") != state.get("revision"):
            raise ValueError("Stale user model revision; refresh and select again")

    def _selection(self, mesh, raw: Any, task_id: str) -> dict[str, Any]:
        if not isinstance(raw, dict):
            raise ValueError("A surface selection is required")
        if raw.get("coordinate_space") != "USER_MODEL_COORDINATES_MM_Z_UP":
            raise ValueError("Selection must use user model millimetres, Z-up")
        if raw.get("object_id") != f"user-model:{task_id}:model":
            raise ValueError("Selected user model object is no longer present")
        try:
            triangle_index = int(raw["triangle_index"])
        except (KeyError, TypeError, ValueError) as exc:
            raise ValueError("triangle_index is required") from exc
        if triangle_index < 0 or triangle_index >= len(mesh.faces):
            raise ValueError("Selected triangle is outside the current mesh")
        bary = np.asarray(raw.get("barycentric"), dtype=np.float64)
        if bary.shape != (3,) or not np.all(np.isfinite(bary)) or np.any(bary < -1e-6):
            raise ValueError("barycentric must contain three finite non-negative values")
        total = float(bary.sum())
        if total <= 1e-9:
            raise ValueError("barycentric values cannot sum to zero")
        bary /= total
        tri = mesh.faces[triangle_index]
        point = (mesh.vertices[tri] * bary[:, None]).sum(axis=0)
        try:
            radius = float(raw.get("radius_mm", 1.0))
        except (TypeError, ValueError) as exc:
            raise ValueError("radius_mm must be a positive number") from exc
        if not math.isfinite(radius) or radius <= 0:
            raise ValueError("radius_mm must be a positive number")
        return {
            "type": "surface",
            "coordinate_space": "USER_MODEL_COORDINATES_MM_Z_UP",
            "object_id": f"user-model:{task_id}:model",
            "triangle_index": triangle_index,
            "barycentric": bary.tolist(),
            "point_mm": point.astype(float).tolist(),
            "radius_mm": radius,
        }

    def _deform(self, mesh, plan):
        out = mesh.copy()
        vertices = np.asarray(out.vertices, dtype=np.float64)
        point = np.asarray(plan["request"]["selection"]["point_mm"], dtype=np.float64)
        radius = float(plan["request"]["selection"]["radius_mm"])
        distance = float(plan["request"]["operation"]["distance_mm"])
        distances = np.linalg.norm(vertices - point, axis=1)
        weights = np.clip(1.0 - distances / radius, 0.0, 1.0) ** 2
        normals = np.asarray(out.vertex_normals, dtype=np.float64).copy()
        normals[~np.isfinite(normals)] = 0.0
        lengths = np.linalg.norm(normals, axis=1)
        lengths[lengths < 1e-12] = 1.0
        normals /= lengths[:, None]
        mask = weights > 0
        vertices[mask] += normals[mask] * (distance * weights[mask])[:, None]
        out.vertices = vertices
        return out

    @staticmethod
    def _load_mesh(path: Path):
        try:
            import trimesh
        except ImportError as exc:
            raise RuntimeError("User model editing requires trimesh") from exc
        try:
            loaded = trimesh.load_mesh(str(path), process=True)
        except Exception as exc:
            raise ValueError(f"Could not parse uploaded mesh: {exc}") from exc
        if isinstance(loaded, trimesh.Scene):
            meshes = [geometry for geometry in loaded.geometry.values() if isinstance(geometry, trimesh.Trimesh)]
            if not meshes:
                raise ValueError("Uploaded file contains no mesh geometry")
            loaded = trimesh.util.concatenate(meshes)
        if not isinstance(loaded, trimesh.Trimesh):
            raise ValueError("Uploaded file is not a supported triangle mesh")
        loaded.remove_unreferenced_vertices()
        return loaded

    @staticmethod
    def _validate_mesh(mesh) -> None:
        vertices = np.asarray(mesh.vertices)
        faces = np.asarray(mesh.faces)
        if len(vertices) == 0 or len(faces) == 0:
            raise ValueError("Uploaded model contains no triangles")
        if len(vertices) > MAX_VERTICES or len(faces) > MAX_TRIANGLES:
            raise ValueError(
                f"Mesh exceeds viewer limits ({MAX_VERTICES} vertices / {MAX_TRIANGLES} triangles)"
            )
        if not np.all(np.isfinite(vertices)):
            raise ValueError("Mesh contains non-finite coordinates")

    @staticmethod
    def _mesh_revision(mesh) -> str:
        # STL is a float32 interchange format; quantize the digest so a
        # write/reload round trip does not look like an external mutation.
        vertices = np.round(np.asarray(mesh.vertices, dtype=np.float64), decimals=5)
        faces = np.asarray(mesh.faces, dtype=np.int64)
        digest = hashlib.sha256()
        digest.update(vertices.tobytes(order="C"))
        digest.update(faces.tobytes(order="C"))
        return digest.hexdigest()

    @staticmethod
    def _export(mesh, path: Path) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        mesh.export(str(path), file_type="stl")

    @staticmethod
    def _save_state(task_dir: Path, state: dict[str, Any]) -> None:
        target = task_dir / "state.json"
        temporary = task_dir / "state.json.tmp"
        temporary.write_text(json.dumps(state, indent=2, allow_nan=False), encoding="utf-8")
        os.replace(temporary, target)

    def _response(self, task_dir: Path, state: dict[str, Any], mesh) -> dict[str, Any]:
        task_id = state["task_id"]
        pending = state.get("pending")
        artifact_name = "preview.stl" if pending else "model.stl"
        artifact_path = task_dir / artifact_name
        artifact = {
            "backend": "user-model",
            "format": "STL",
            "path": str(artifact_path.relative_to(self.root.parent)),
            "url": f"/artifacts/user_models/{task_id}/{artifact_name}",
            "bytes": artifact_path.stat().st_size,
            "sha256": hashlib.sha256(artifact_path.read_bytes()).hexdigest(),
            "vertex_count": int(len(mesh.vertices)),
            "triangle_count": int(len(mesh.faces)),
            "watertight": bool(mesh.is_watertight),
            "topology_status": "PASS" if mesh.is_watertight else "REVIEW",
            "bounds_mm": np.asarray(mesh.bounds).astype(float).tolist(),
            "volume_mm3": abs(float(mesh.volume)) if math.isfinite(float(mesh.volume)) else None,
            "source_filename": state["source_filename"],
        }
        object_id = f"user-model:{task_id}:model"
        object_record = {
            "id": object_id,
            "name": state["source_filename"],
            "type": "MESH",
            "matrix_world": [[1, 0, 0, 0], [0, 1, 0, 0], [0, 0, 1, 0], [0, 0, 0, 1]],
            "vertices": np.asarray(mesh.vertices).astype(float).tolist(),
            "triangles": np.asarray(mesh.faces).astype(int).tolist(),
            "marker": None,
            "editable": True,
            "materials": [],
            "mesh_channel_fingerprint": None,
            "paths": [],
            "hidden": False,
            "hide_render": False,
        }
        scene = {
            "revision": state["revision"],
            "coordinate_space": "USER_MODEL_COORDINATES_MM_Z_UP",
            "unit": "mm",
            "objects": [object_record],
            "annotations": state.get("annotations", []),
            "history": state.get("history", []),
            "pending": state.get("pending"),
            "capabilities": {
                "user_model_upload": True,
                "spatial_comments": True,
                "spatial_offset": True,
                "reversible_preview": True,
                "direct_mesh_edit": True,
            },
            "persistence": "Original upload is preserved; edits are task-owned and reversible until accepted.",
            "artifact": artifact,
        }
        return {"task_id": task_id, "scene": scene, "artifact": artifact}
