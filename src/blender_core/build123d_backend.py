"""Small task-owned build123d backend for portal generation and spatial review.

This backend deliberately produces the same evaluated-geometry shape consumed by
the portal viewer, but does not pretend that an STL triangle is a stable CAD
feature selector. Comments are persisted against the generated artifact
revision; future parametric edits should promote a comment to a named feature
or dimension before regeneration.
"""

from __future__ import annotations

import hashlib
import json
import math
import re
import tempfile
import uuid
from pathlib import Path
from typing import Any

from .modeling.geometry import digest, positive, surface_region, vector


TASK_ID = re.compile(r"^[0-9a-f]{32}$")
MAX_DIMENSION_MM = 1_000_000.0


class Build123dBackend:
    """Generate bounded build123d artifacts and preserve review comments."""

    def __init__(self, artifacts_root: Path):
        self.root = Path(artifacts_root).resolve() / "build123d"
        self.root.mkdir(parents=True, exist_ok=True)

    @staticmethod
    def _dimensions(request: dict[str, Any]) -> list[float]:
        raw = request.get("dimensions_mm")
        if not isinstance(raw, (list, tuple)) or len(raw) != 3:
            raise ValueError("dimensions_mm must contain exactly three values")
        values = [float(value) for value in raw]
        if not all(math.isfinite(value) and 0 < value <= MAX_DIMENSION_MM for value in values):
            raise ValueError("dimensions_mm must contain finite values between 0 and 1,000,000 mm")
        return values

    @staticmethod
    def _technique(request: dict[str, Any]) -> str:
        technique = str(request.get("technique", "box")).strip().lower()
        if technique not in {"box", "cylinder", "sphere"}:
            raise ValueError("build123d supports box, cylinder, and sphere in the portal MVP")
        return technique

    def _task_dir(self, task_id: str) -> Path:
        if not TASK_ID.fullmatch(str(task_id)):
            raise ValueError("Invalid build123d task id")
        directory = (self.root / str(task_id)).resolve()
        try:
            directory.relative_to(self.root)
        except ValueError as exc:
            raise ValueError("Task path escapes the build123d artifact root") from exc
        return directory

    @staticmethod
    def _sha256(path: Path) -> str:
        return hashlib.sha256(path.read_bytes()).hexdigest()

    @staticmethod
    def _load_mesh(path: Path):
        try:
            import trimesh
        except ImportError as exc:  # pragma: no cover - environment dependent
            raise RuntimeError("build123d portal mode requires trimesh") from exc
        loaded = trimesh.load_mesh(path, process=True)
        if isinstance(loaded, trimesh.Scene):
            if not loaded.geometry:
                raise ValueError("Generated STL contains no geometry")
            loaded = trimesh.util.concatenate(tuple(loaded.geometry.values()))
        if loaded.vertices.size == 0 or loaded.faces.size == 0:
            raise ValueError("Generated STL contains no mesh faces")
        return loaded

    def _manifest(self, task_id: str) -> Path:
        return self._task_dir(task_id) / "manifest.json"

    def _read_manifest(self, task_id: str) -> dict[str, Any]:
        path = self._manifest(task_id)
        if not path.is_file():
            raise ValueError("build123d task artifact was not found")
        try:
            return json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            raise ValueError("build123d task manifest is unreadable") from exc

    @staticmethod
    def _write_manifest(path: Path, manifest: dict[str, Any]) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        with tempfile.NamedTemporaryFile(
            "w", encoding="utf-8", dir=path.parent, prefix=".manifest-", delete=False
        ) as handle:
            temporary = Path(handle.name)
            json.dump(manifest, handle, indent=2, sort_keys=True, allow_nan=False)
            handle.write("\n")
        temporary.replace(path)

    def _scene(self, manifest: dict[str, Any]) -> dict[str, Any]:
        task_id = manifest["task_id"]
        stl = self._task_dir(task_id) / "model.stl"
        if self._sha256(stl) != manifest["artifact"]["sha256"]:
            raise ValueError("build123d artifact bytes changed; regenerate the task")
        mesh = self._load_mesh(stl)
        object_id = f"build123d:{task_id}:model"
        vertices = mesh.vertices.tolist()
        triangles = mesh.faces.tolist()
        artifact = manifest["artifact"]
        return {
            "revision": manifest["revision"],
            "coordinate_space": "BUILD123D_WORLD_MM_Z_UP",
            "unit": "mm",
            "objects": [
                {
                    "id": object_id,
                    "name": manifest["spec"].get("name") or "build123d model",
                    "type": "MESH",
                    "matrix_world": [
                        [1, 0, 0, 0],
                        [0, 1, 0, 0],
                        [0, 0, 1, 0],
                        [0, 0, 0, 1],
                    ],
                    "vertices": vertices,
                    "triangles": triangles,
                    "marker": None,
                    "editable": True,
                    "materials": [],
                    "mesh_channel_fingerprint": None,
                    "paths": [],
                    "hidden": False,
                    "hide_render": False,
                }
            ],
            "annotations": manifest.get("annotations", []),
            "history": [],
            "pending": None,
            "capabilities": {
                "build123d": True,
                "spatial_comments": True,
                "parametric_regeneration": True,
                "direct_mesh_edit": False,
            },
            "persistence": "Saved as a task-owned build123d artifact and manifest.",
            "artifact": artifact,
        }

    def build(self, request: dict[str, Any]) -> dict[str, Any]:
        technique = self._technique(request)
        dimensions = self._dimensions(request)
        description = str(request.get("description", "")).strip()
        if len(description) > 2000:
            raise ValueError("description must be at most 2,000 characters")
        if technique == "cylinder" and abs(dimensions[0] - dimensions[1]) > 1e-6:
            raise ValueError("cylinder requires equal X/Y diameters")
        if technique == "sphere" and max(dimensions) - min(dimensions) > 1e-6:
            raise ValueError("sphere requires equal X/Y/Z diameters")

        try:
            from build123d import Box, Cylinder, Sphere, export_stl
        except ImportError as exc:  # pragma: no cover - environment dependent
            raise RuntimeError("build123d portal mode requires the build123d package") from exc

        if technique == "box":
            part = Box(*dimensions)
        elif technique == "cylinder":
            part = Cylinder(dimensions[0] / 2, dimensions[2])
        else:
            part = Sphere(dimensions[0] / 2)

        task_id = str(request.get("task_id") or uuid.uuid4().hex)
        directory = self._task_dir(task_id)
        directory.mkdir(parents=True, exist_ok=False)
        stl = directory / "model.stl"
        export_stl(part, str(stl))
        if not stl.is_file() or stl.stat().st_size == 0:
            raise RuntimeError("build123d did not produce a non-empty STL")
        mesh = self._load_mesh(stl)

        artifact = {
            "backend": "build123d",
            "format": "STL",
            "path": f"artifacts/build123d/{task_id}/model.stl",
            "url": f"/artifacts/build123d/{task_id}/model.stl",
            "bytes": stl.stat().st_size,
            "sha256": self._sha256(stl),
            "triangle_count": int(len(mesh.faces)),
            "watertight": bool(mesh.is_watertight),
            "topology_status": "PASS" if mesh.is_watertight else "REVIEW",
            "volume_mm3": float(abs(mesh.volume)),
            "bounds_mm": mesh.bounds.tolist(),
        }
        spec = {
            "name": str(request.get("name", "build123d model")).strip() or "build123d model",
            "description": description,
            "technique": technique,
            "dimensions_mm": dimensions,
        }
        manifest = {
            "task_id": task_id,
            "backend": "build123d",
            "spec": spec,
            "artifact": artifact,
            "revision": digest({"spec": spec, "artifact_sha256": artifact["sha256"]}),
            "annotations": [],
        }
        self._write_manifest(directory / "manifest.json", manifest)
        return {"scene": self._scene(manifest), "artifact": artifact, "task_id": task_id}

    def snapshot(self, request: dict[str, Any]) -> dict[str, Any]:
        manifest = self._read_manifest(str(request.get("task_id", "")))
        return {"scene": self._scene(manifest), "artifact": manifest["artifact"], "task_id": manifest["task_id"]}

    def comment(self, request: dict[str, Any]) -> dict[str, Any]:
        task_id = str(request.get("task_id", ""))
        manifest = self._read_manifest(task_id)
        if request.get("revision") != manifest["revision"]:
            raise ValueError("Stale build123d artifact revision; refresh and select again")
        instruction = str(request.get("instruction", "")).strip()
        if not instruction or len(instruction) > 2000:
            raise ValueError("Attach a comment (1–2,000 characters)")
        selection = request.get("selection", {})
        if selection.get("type") != "surface":
            raise ValueError("build123d comments require a visible surface pin")
        scene = self._scene(manifest)
        record = scene["objects"][0]
        if selection.get("object_id") != record["id"]:
            raise ValueError("Selected build123d object is no longer present")
        if selection.get("coordinate_space") != "BUILD123D_WORLD_MM_Z_UP":
            raise ValueError("Selection must use build123d world millimetres, Z-up")
        point, weights = surface_region(
            record["vertices"],
            record["triangles"],
            selection.get("triangle_index"),
            selection.get("barycentric"),
            selection.get("radius_mm"),
        )
        if not weights:
            raise ValueError("No vertices inside the commented region; enlarge it")
        normalized = {
            "type": "surface",
            "coordinate_space": "BUILD123D_WORLD_MM_Z_UP",
            "object_id": record["id"],
            "triangle_index": int(selection["triangle_index"]),
            "barycentric": vector(selection["barycentric"], "barycentric"),
            "point_mm": point,
            "radius_mm": positive(selection["radius_mm"], "radius_mm"),
        }
        annotation = {
            "id": uuid.uuid4().hex,
            "kind": "spatial_comment",
            "status": "open",
            "revision": manifest["revision"],
            "instruction": instruction,
            "target": {"object_id": record["id"], "object_name": record["name"]},
            "selection": normalized,
            "region": {
                "method": "surface_geodesic_radius",
                "affected_vertex_count": len(weights),
            },
        }
        annotations = manifest.setdefault("annotations", [])
        if len(annotations) >= 100:
            raise ValueError("Annotation limit reached; delete an annotation first")
        annotations.append(annotation)
        self._write_manifest(self._manifest(task_id), manifest)
        return {
            "annotation": annotation,
            "region": {
                "object_id": record["id"],
                "point_mm": point,
                "affected_vertices": sorted(weights),
            },
            "scene": self._scene(manifest),
        }

    def dispatch(self, action: str, request: dict[str, Any]) -> dict[str, Any]:
        if action == "build":
            return self.build(request)
        if action == "snapshot":
            return self.snapshot(request)
        if action == "comment":
            return self.comment(request)
        raise ValueError(f"Unsupported build123d action: {action}")
