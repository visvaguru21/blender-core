#!/usr/bin/env python3
"""Unified web server for CAD generation, mesh analysis, print optimization, and developer dashboard."""
import argparse
import io
import json
import os
from pathlib import Path
import secrets
import sys
import tempfile
import uuid
import zipfile
import threading
from http.server import ThreadingHTTPServer, BaseHTTPRequestHandler
import urllib.parse


root = os.path.dirname(os.path.abspath(__file__))
src = os.path.join(os.path.dirname(root), "src")
tools_path = os.path.join(os.path.dirname(root), "tools")
sys.path.insert(0, os.path.dirname(root))
sys.path.insert(0, src)
sys.path.insert(0, tools_path)

WORKSPACE_ROOT = Path(os.path.dirname(root)).resolve()

from blender_core.codegen import generate_to_dir
from optimizer.models import (
    OptimizeRequest,
    PartSpec,
    SliceRequest,
    JobFeedback,
)
from optimizer.profiles import MATERIAL_PROFILES, PRINTER_PROFILES
from optimizer.rules import optimize_print
from optimizer.mesh_analyzer import analyze_mesh_file, repair_mesh_file
from optimizer.orientation_advisor import recommend_best_orientation
from optimizer.slicer_bridge import slice_mesh_with_slicer, export_slicer_config
from optimizer.job_store import job_store

from blender_core.mcp.bridge_protocol import BridgeClient, BridgeError, BridgeRemoteError

from blender_core.runtime.web_api import (
    get_repo_overview,
    get_repo_features,
    get_repo_doctor,
    get_repo_skills,
    get_repo_benchmarks,
    get_repo_tools_blender,
    get_repo_artifacts,
    dispatch_benchmark_job,
    get_benchmark_job,
    list_benchmark_jobs,
    get_lithophane_filaments,
    get_lithophane_presets,
    generate_lithophane_job,
)
from blender_core.runtime.security import (
    WorkspacePathError,
    bounded_content_length,
    resolve_in_scope,
    token_is_authorized,
)
from blender_core.lithophane.jobs import LithophaneJobManager
from blender_core.lithophane.project import create_project_archive, open_project_archive, MAX_ARCHIVE_BYTES
from blender_core.lithophane.calibration import build_calibration_profile, generate_step_wedge_card, generate_tone_verification_mesh
from blender_core.lithophane.slicer_bambu import export_binary_stl
from blender_core.lithophane.spec import LithophaneSpec
from blender_core.lithophane.print_handoff import available_local_slicers, open_model_in_slicer
from blender_core.lithophane.stand import make_panel_stand, lightbox_plan
from blender_core.lithophane.qa import audit_mesh
from blender_core.lithophane.slicer_adapter import verify_bambu_slice
from blender_core.lithophane.color_study import analyze_color_channels
import base64
import binascii
import numpy as np


FRONTEND_DIST_ROOT = (WORKSPACE_ROOT / "frontend" / "dist").resolve()
ARTIFACTS_ROOT = (WORKSPACE_ROOT / "artifacts").resolve()
_LITHOPHANE_MANAGERS = {}
_LITHOPHANE_MANAGERS_LOCK = threading.Lock()


def lithophane_manager():
    key = str(WORKSPACE_ROOT.resolve())
    with _LITHOPHANE_MANAGERS_LOCK:
        if key not in _LITHOPHANE_MANAGERS:
            _LITHOPHANE_MANAGERS[key] = LithophaneJobManager(WORKSPACE_ROOT)
        return _LITHOPHANE_MANAGERS[key]
MAX_REQUEST_BODY_BYTES = int(
    os.environ.get("BLENDER_CORE_MAX_REQUEST_BYTES", str(192 * 1024 * 1024))
)


MIME_TYPES = {
    ".html": "text/html; charset=utf-8",
    ".js": "application/javascript; charset=utf-8",
    ".css": "text/css; charset=utf-8",
    ".json": "application/json; charset=utf-8",
    ".png": "image/png",
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".svg": "image/svg+xml",
    ".stl": "model/stl",
    ".3mf": "application/vnd.ms-package.3dmanufacturing-3dmodel+xml",
    ".zip": "application/zip",
    ".txt": "text/plain; charset=utf-8",
    ".ico": "image/x-icon",
}

INDEX_HTML = """<!doctype html>
<html>
<head>
  <meta charset="utf-8">
  <title>Blender Core - 3D Print Preparation Engine</title>
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <style>
    body { font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif; background: #0f172a; color: #f8fafc; margin: 0; padding: 2rem; }
    .container { max-width: 900px; margin: 0 auto; }
    h1 { color: #38bdf8; font-size: 2rem; margin-bottom: 0.5rem; }
    p { color: #94a3b8; font-size: 1rem; line-height: 1.5; }
    .badge { display: inline-block; background: #0284c7; color: white; padding: 4px 10px; border-radius: 9999px; font-size: 0.8rem; font-weight: bold; margin-bottom: 1.5rem; }
    .card { background: #1e293b; border: 1px solid #334155; border-radius: 12px; padding: 1.5rem; margin-bottom: 1.5rem; }
    label { display: block; font-weight: 500; margin-bottom: 0.5rem; color: #cbd5e1; }
    textarea, input, select { width: 100%; box-sizing: border-box; padding: 0.75rem; background: #0f172a; border: 1px solid #475569; border-radius: 8px; color: #f8fafc; font-family: monospace; font-size: 0.95rem; margin-bottom: 1rem; }
    button { background: #0284c7; color: white; border: none; padding: 0.75rem 1.5rem; border-radius: 8px; font-weight: 600; cursor: pointer; transition: background 0.2s; }
    button:hover { background: #0369a1; }
    pre { background: #020617; border: 1px solid #1e293b; padding: 1rem; border-radius: 8px; overflow-x: auto; color: #38bdf8; }
  </style>
</head>
<body>
  <div class="container">
    <div class="badge">Blender-Core Active Backend</div>
    <h1>3D Print Preparation Engine</h1>
    <p>Headless CAD generation, Trimesh inspection, build orientation advisor, and Bambu P1S automated slicing.</p>
    
    <div class="card">
      <h2>Generate CAD ZIP (/api/generate)</h2>
      <form id="genForm">
        <label>PartSpec JSON:</label>
        <textarea id="specInput" rows="6">{"type": "cube", "size": [40, 40, 20], "backend": "openscad"}</textarea>
        <button type="submit">Download CAD ZIP</button>
      </form>
    </div>
    
    <div class="card">
      <h2>API Endpoints Summary</h2>
      <pre>
GET  /api/repo/overview     -> Live scope, status, tests count, git revision
GET  /api/repo/features     -> Dynamic feature matrix
GET  /api/repo/doctor       -> System diagnostic status
GET  /api/repo/skills       -> 14 registered skills directory
GET  /api/repo/benchmarks   -> 10 regression benchmark scenarios
POST /api/repo/benchmarks/run -> Async benchmark runner
GET  /api/lithophane/filaments -> Calibrated filament database
GET  /api/lithophane/presets   -> Form factor presets
POST /api/lithophane/generate  -> Image-to-lithophane 2-manifold generator
GET  /api/printers          -> Available printer profiles
GET  /api/materials         -> Available filament materials
POST /api/optimize          -> Explainable rule-based print optimizer
POST /api/generate          -> JSON CAD generation to ZIP
POST /api/analyze-mesh      -> Watertight QA, bounding box & overhangs
POST /api/optimize-orientation -> Multi-objective build rotation advisor
POST /api/slice             -> Automated slicing / physics telemetry
GET  /api/export-profile    -> Download Bambu/Prusa configuration
GET  /api/jobs              -> Historical optimization and slicing jobs
POST /api/jobs/{id}/feedback -> Record print failure/success outcomes
      </pre>
    </div>
  </div>
</body>
</html>
"""


class Handler(BaseHTTPRequestHandler):
    auth_token = os.environ.get("BLENDER_CORE_DASHBOARD_TOKEN")

    def _local_request(self):
        host = self.headers.get("Host")
        origin = self.headers.get("Origin")
        try:
            if host:
                parsed_host = urllib.parse.urlsplit("//" + host).hostname
                if parsed_host not in {"127.0.0.1", "localhost", "::1"}:
                    return False
            if origin:
                parsed_origin = urllib.parse.urlsplit(origin)
                if parsed_origin.scheme not in {"http", "https"} or parsed_origin.hostname not in {"127.0.0.1", "localhost", "::1"}:
                    return False
        except ValueError:
            return False
        return True

    def do_HEAD(self):
        self.do_GET()

    def do_GET(self):
        if not self._local_request():
            return self._json({"error": "Local host required"}, 403)
        parsed = urllib.parse.urlparse(self.path)
        path = parsed.path
        query = urllib.parse.parse_qs(parsed.query)

        # Developer & Repository Endpoints
        if path == "/api/session":
            if not self._authorized():
                return self._json({"error": "Open the connection link printed by the launcher"}, 401)
            return self._json({"application": "blender-core", "authenticated": True})
        elif path == "/api/repo/overview":
            self._json(get_repo_overview(WORKSPACE_ROOT))
        elif path == "/api/repo/features":
            self._json({"features": get_repo_features(WORKSPACE_ROOT)})
        elif path == "/api/repo/doctor":
            self._json(get_repo_doctor(WORKSPACE_ROOT))
        elif path == "/api/repo/skills":
            self._json({"skills": get_repo_skills(WORKSPACE_ROOT)})
        elif path == "/api/repo/benchmarks":
            self._json({"benchmarks": get_repo_benchmarks()})
        elif path == "/api/repo/benchmarks/jobs":
            self._json({"jobs": list_benchmark_jobs()})
        elif path.startswith("/api/repo/benchmarks/jobs/"):
            job_id = path[len("/api/repo/benchmarks/jobs/"):]
            job = get_benchmark_job(job_id)
            if not job:
                self._json({"error": "Job not found"}, 404)
            else:
                self._json(job)
        elif path == "/api/repo/tools/blender":
            self._json(get_repo_tools_blender(WORKSPACE_ROOT))
        elif path == "/api/repo/artifacts":
            artifacts = get_repo_artifacts(WORKSPACE_ROOT)
            if not self._authorized():
                artifacts = [a for a in artifacts if not a["task_id"].startswith("litho_")]
            self._json({"artifacts": artifacts})
        elif path == "/api/user-model/limits":
            try:
                from blender_core.user_model_backend import MAX_SOURCE_BYTES

                self._json({"max_upload_bytes": MAX_SOURCE_BYTES})
            except ImportError as exc:
                self._json({"status": "blocked", "error": str(exc)}, 503)

        # Lithophane Studio Endpoints
        elif path == "/api/lithophane/filaments":
            self._json({"filaments": get_lithophane_filaments()})
        elif path == "/api/lithophane/presets":
            self._json({"presets": get_lithophane_presets()})
        elif path == "/api/lithophane/slicers":
            self._json({"slicers": available_local_slicers()})
        elif path == "/api/lithophane/calibration/coupon":
            if not self._authorized():
                return self._json({"error": "Authentication required"}, 401)
            with tempfile.TemporaryDirectory() as directory:
                output = Path(directory) / "transmission-coupon.stl"
                steps = [round(float(value), 3) for value in np.linspace(0.6, 4.0, 12)]
                export_binary_stl(*generate_step_wedge_card(steps, step_width_mm=15.0), output)
                self._send_file(output.read_bytes(), "model/stl", output.name)
        elif path.startswith("/api/lithophane/jobs/"):
            if not self._authorized():
                return self._json({"error": "Authentication required"}, 401)
            try:
                job = lithophane_manager().get(path.removeprefix("/api/lithophane/jobs/"))
                self._json(job if job is not None else {"error": "Job not found"}, 200 if job else 404)
            except ValueError:
                self._json({"error": "Job not found"}, 404)

        # Existing Print Optimizer Endpoints
        elif path == "/api/printers":
            self._json({"printers": {k: v.model_dump() for k, v in PRINTER_PROFILES.items()}})
        elif path == "/api/materials":
            self._json({"materials": {k: v.model_dump() for k, v in MATERIAL_PROFILES.items()}})
        elif path == "/api/jobs":
            self._json({"jobs": [j.model_dump() for j in job_store.list_jobs()]})
        elif path.startswith("/api/jobs/"):
            job_id = path[len("/api/jobs/"):]
            job = job_store.get_job(job_id)
            if not job:
                self._json({"error": "Job not found"}, 404)
            else:
                self._json(job.model_dump())
        elif path == "/api/export-profile":
            fmt = query.get("format", ["bambu_json"])[0]
            part_spec = {"length_mm": 100, "width_mm": 50, "height_mm": 20, "material": "PLA", "intent": "functional"}
            req = OptimizeRequest(
                part=part_spec,  # type: ignore
                printer=PRINTER_PROFILES["generic_04_nozzle"],
                material=MATERIAL_PROFILES["PLA"]
            )
            res = optimize_print(req)
            content = export_slicer_config(res.slicer_settings, format_type=fmt)
            mime = "application/json" if fmt == "bambu_json" else "text/plain"
            fname = "bambu_settings.json" if fmt == "bambu_json" else "prusa_config.ini"
            self._send_file(content.encode("utf-8"), mime, fname)
        elif path.startswith("/artifacts/"):
            rel = urllib.parse.unquote(path[len("/artifacts/"):])
            try:
                full_path = resolve_in_scope(ARTIFACTS_ROOT, Path(rel), must_exist=True)
            except (WorkspacePathError, OSError, ValueError):
                self._json({"error": "Artifact file not found"}, 404)
                return
            # Check the canonical path: an in-root "../" alias must not bypass
            # protection for photo originals or their derived artifacts.
            relative_parts = full_path.relative_to(ARTIFACTS_ROOT).parts
            task_name = relative_parts[0] if relative_parts else ""
            if (task_name == "user_models" or task_name.startswith("litho_")) and not self._authorized():
                self._json({"error": "Authentication required"}, 401)
                return
            if full_path.is_file():
                ext = full_path.suffix.lower()
                mime = MIME_TYPES.get(ext, "application/octet-stream")
                with open(full_path, "rb") as f:
                    data = f.read()
                self._send_file(data, mime, full_path.name)
                return
            else:
                self._json({"error": "Artifact file not found"}, 404)
                return
        else:
            if path.startswith("/api/"):
                self._json({"error": f"API route not found: {path}"}, 404)
                return

            # Static files from frontend/dist (SPA support)
            if FRONTEND_DIST_ROOT.is_dir():
                rel_path = urllib.parse.unquote(path.lstrip("/"))
                try:
                    target_file = resolve_in_scope(
                        FRONTEND_DIST_ROOT,
                        Path(rel_path) if rel_path else Path("index.html"),
                    )
                except (WorkspacePathError, OSError, ValueError):
                    self._json({"error": "Static file not found"}, 404)
                    return
                if not target_file.is_file():
                    target_file = FRONTEND_DIST_ROOT / "index.html"

                if target_file.is_file():
                    ext = target_file.suffix.lower()
                    mime = MIME_TYPES.get(ext, "application/octet-stream")
                    with open(target_file, "rb") as f:
                        data = f.read()
                    self._send_bytes(data, mime)
                    return
            if path == "/" or path == "":
                self._send(INDEX_HTML, "text/html")
            else:
                self.send_error(404)

    def do_POST(self):
        if not self._local_request():
            return self._json({"error": "Local host required"}, 403)
        parsed = urllib.parse.urlparse(self.path)
        path = parsed.path

        if not self._authorized():
            return self._json({"error": "Authentication required"}, 401)
        try:
            self._content_length(require_body=True)
        except ValueError as exc:
            return self._json({"error": str(exc)}, 400)
        except OverflowError as exc:
            return self._json({"error": str(exc)}, 413)

        if path.startswith("/api/modeling/"):
            action = path.removeprefix("/api/modeling/")
            if action not in {
                "snapshot",
                "plan",
                "annotate",
                "comment",
                "apply",
                "accept",
                "undo",
                "marker",
                "unmarker",
                "delete_annotation",
                "export",
                "build_plan",
                "build",
            }:
                return self._json({"error": "Unsupported modeling action"}, 404)
            try:
                payload = self._read_json()
                if not isinstance(payload, dict):
                    raise ValueError("Request must be an object")
                if action == "build_plan":
                    from blender_core.modeling.planner import make_plan
                    return self._json(make_plan(payload))
                client = BridgeClient(request_timeout=120 if action == "build" else 30)
                try:
                    result = client.call("modeling", {"action": action, "request": payload})
                finally:
                    client.close()
                return self._json(result)
            except BridgeRemoteError as exc:
                return self._json({"status": "failed", "error": str(exc)}, 409 if "Stale" in str(exc) else 422)
            except BridgeError as exc:
                return self._json({"status": "blocked", "error": str(exc)}, 503)
            except (ValueError, KeyError, TypeError) as exc:
                return self._json({"status": "failed", "error": str(exc)}, 422)
        elif path.startswith("/api/build123d/"):
            action = path.removeprefix("/api/build123d/")
            if action not in {"build", "snapshot", "comment"}:
                return self._json({"error": "Unsupported build123d action"}, 404)
            try:
                from blender_core.build123d_backend import Build123dBackend

                payload = self._read_json()
                if not isinstance(payload, dict):
                    raise ValueError("Request must be an object")
                result = Build123dBackend(ARTIFACTS_ROOT).dispatch(action, payload)
                return self._json(result)
            except (ValueError, KeyError, TypeError) as exc:
                return self._json({"status": "failed", "error": str(exc)}, 422)
            except (ImportError, RuntimeError) as exc:
                return self._json({"status": "blocked", "error": str(exc)}, 503)
        elif path.startswith("/api/user-model/"):
            action = path.removeprefix("/api/user-model/")
            if action not in {"upload", "snapshot", "comment", "plan", "apply", "accept", "undo"}:
                return self._json({"error": "Unsupported user model action"}, 404)
            try:
                from blender_core.user_model_backend import UserModelBackend

                payload = self._read_json()
                if not isinstance(payload, dict):
                    raise ValueError("Request must be an object")
                result = UserModelBackend(ARTIFACTS_ROOT).dispatch(action, payload)
                return self._json(result)
            except (ValueError, KeyError, TypeError) as exc:
                return self._json({"status": "failed", "error": str(exc)}, 422)
            except (ImportError, RuntimeError) as exc:
                return self._json({"status": "blocked", "error": str(exc)}, 503)
        elif path == "/api/repo/benchmarks/run":
            return self._run_benchmark_async()
        elif path == "/api/optimize":
            return self._optimize()
        elif path == "/api/generate":
            return self._api_generate()
        elif path == "/generate":
            return self._form_generate()
        elif path == "/api/analyze-mesh":
            return self._analyze_mesh()
        elif path == "/api/repair-mesh":
            return self._repair_mesh()
        elif path == "/api/optimize-orientation":
            return self._optimize_orientation()
        elif path == "/api/slice":
            return self._slice()
        elif path == "/api/lithophane/generate":
            return self._generate_lithophane()
        elif path == "/api/lithophane/jobs":
            try:
                payload = self._read_json()
                if not isinstance(payload, dict):
                    raise ValueError("Request must be an object")
                verify_blender = payload.get("verify_in_blender", False)
                if not isinstance(verify_blender, bool):
                    raise ValueError("verify_in_blender must be true or false")
                experimental = payload.get("allow_experimental_shapes", False)
                if not isinstance(experimental, bool):
                    raise ValueError("allow_experimental_shapes must be true or false")
                job = lithophane_manager().start(
                    payload.get("image"), payload.get("spec", {}), run_blender=verify_blender,
                    allow_experimental_shapes=experimental,
                )
                return self._json(job, 202)
            except (ValueError, TypeError) as exc:
                return self._json({"error": str(exc)}, 422)
            except RuntimeError as exc:
                return self._json({"error": str(exc)}, 429)
        elif path == "/api/lithophane/projects/export":
            try:
                payload = self._read_json()
                archive = create_project_archive(
                    payload.get("image"), payload.get("spec", {}),
                    include_source=payload.get("include_source", True),
                )
                return self._send_file(archive, "application/zip", "lithophane-project.litho")
            except (ValueError, TypeError, AttributeError) as exc:
                return self._json({"error": str(exc)}, 422)
        elif path == "/api/lithophane/projects/import":
            try:
                payload = self._read_json()
                encoded = payload.get("archive", "")
                if not isinstance(encoded, str) or ";base64," not in encoded:
                    raise ValueError("A base64 project archive is required")
                raw = base64.b64decode(encoded.split(";base64,", 1)[1], validate=True)
                if len(raw) > MAX_ARCHIVE_BYTES:
                    raise ValueError("Project archive exceeds the 96 MiB limit")
                return self._json(open_project_archive(raw))
            except (ValueError, TypeError, AttributeError, binascii.Error) as exc:
                return self._json({"error": str(exc)}, 422)
        elif path == "/api/lithophane/calibration/solve":
            try:
                payload = self._read_json()
                profile = build_calibration_profile(
                    payload["measured_thickness_mm"], payload["light_readings"],
                    payload["dark_reference"], payload["open_reference"], payload["process"],
                )
                return self._json({"profile": profile})
            except (ValueError, TypeError, KeyError) as exc:
                return self._json({"error": str(exc)}, 422)
        elif path == "/api/lithophane/calibration/tone-coupon":
            try:
                payload = self._read_json()
                spec = LithophaneSpec.from_dict(payload["spec"])
                with tempfile.TemporaryDirectory() as directory:
                    output = Path(directory) / "tone-verification-coupon.stl"
                    export_binary_stl(*generate_tone_verification_mesh(spec), output)
                    return self._send_file(output.read_bytes(), "model/stl", output.name)
            except (ValueError, TypeError, KeyError) as exc:
                return self._json({"error": str(exc)}, 422)
        elif path == "/api/lithophane/stand":
            try:
                payload = self._read_json()
                vertices, faces, report = make_panel_stand(
                    payload["panel_width_mm"], payload["measured_thickness_mm"],
                    total_clearance_mm=payload.get("total_clearance_mm", 0.5),
                    depth_mm=payload.get("depth_mm", 45.0),
                )
                qa = audit_mesh(vertices, faces, expected_width_mm=report["stand_length_mm"],
                                expected_height_mm=report["stand_height_mm"])
                if qa["status"] != "PASS":
                    raise ValueError("Stand geometry did not pass the closed-mesh check")
                with tempfile.TemporaryDirectory() as directory:
                    output = Path(directory) / "lithophane-stand-unverified-fit.stl"
                    export_binary_stl(vertices, faces, output)
                    return self._send_file(output.read_bytes(), "model/stl", output.name)
            except (ValueError, TypeError, KeyError) as exc:
                return self._json({"error": str(exc)}, 422)
        elif path == "/api/lithophane/lightbox-plan":
            try:
                payload = self._read_json()
                return self._json(lightbox_plan(
                    led_to_panel_mm=payload["led_to_panel_mm"],
                    diffuser=payload["diffuser"],
                    low_voltage_supply=payload["low_voltage_supply"],
                ))
            except (ValueError, TypeError, KeyError) as exc:
                return self._json({"error": str(exc)}, 422)
        elif path == "/api/lithophane/color-study":
            try:
                payload = self._read_json()
                return self._json(analyze_color_channels(payload["image"], payload["spec"]))
            except (ValueError, TypeError, KeyError) as exc:
                return self._json({"error": str(exc)}, 422)
        elif path.startswith("/api/lithophane/jobs/") and path.endswith("/cancel"):
            try:
                job_id = path[len("/api/lithophane/jobs/"):-len("/cancel")]
                job = lithophane_manager().cancel(job_id)
                return self._json(job if job is not None else {"error": "Job not found"}, 200 if job else 404)
            except ValueError:
                return self._json({"error": "Job not found"}, 404)
        elif path.startswith("/api/lithophane/jobs/") and path.endswith("/open-in-slicer"):
            try:
                job_id = path[len("/api/lithophane/jobs/"):-len("/open-in-slicer")]
                job = lithophane_manager().get(job_id)
                if job is None or job["status"] != "COMPLETED" or not job.get("result"):
                    raise ValueError("A completed checked model is required")
                payload = self._read_json()
                stl_path = resolve_in_scope(WORKSPACE_ROOT, Path(job["result"]["stl_path"]), must_exist=True)
                if not stl_path.is_relative_to(ARTIFACTS_ROOT / job_id):
                    raise ValueError("Checked model path is outside the job")
                return self._json(open_model_in_slicer(stl_path, payload.get("slicer_id")))
            except (ValueError, WorkspacePathError, KeyError) as exc:
                return self._json({"error": str(exc)}, 422)
            except RuntimeError as exc:
                return self._json({"error": str(exc)}, 503)
        elif path.startswith("/api/lithophane/jobs/") and path.endswith("/verify-bambu-slice"):
            try:
                job_id = path[len("/api/lithophane/jobs/"):-len("/verify-bambu-slice")]
                job = lithophane_manager().get(job_id)
                if job is None or job["status"] != "COMPLETED" or not job.get("result"):
                    raise ValueError("A completed checked model is required")
                payload = self._read_json()
                stl_path = resolve_in_scope(WORKSPACE_ROOT, Path(job["result"]["stl_path"]), must_exist=True)
                if not stl_path.is_relative_to(ARTIFACTS_ROOT / job_id):
                    raise ValueError("Checked model path is outside the job")
                audit_dir = ARTIFACTS_ROOT / job_id / "rev1" / "slicer_audit" / uuid.uuid4().hex
                report = verify_bambu_slice(stl_path, audit_dir, payload.get("profiles"))
                report["report_artifact_path"] = str((audit_dir / "slicer_audit.json").relative_to(WORKSPACE_ROOT))
                return self._json(report)
            except (ValueError, WorkspacePathError, KeyError) as exc:
                return self._json({"error": str(exc)}, 422)
        elif path.startswith("/api/lithophane/jobs/") and path.endswith("/delete"):
            try:
                job_id = path[len("/api/lithophane/jobs/"):-len("/delete")]
                deleted = lithophane_manager().delete(job_id)
                return self._json({"deleted": deleted}, 200 if deleted else 404)
            except ValueError as exc:
                return self._json({"error": str(exc)}, 409)
        elif path.startswith("/api/jobs/") and path.endswith("/feedback"):
            job_id = path[len("/api/jobs/"): -len("/feedback")]
            return self._submit_feedback(job_id)
        else:
            if path.startswith("/api/"):
                return self._json({"error": f"API route not found: {path}"}, 404)
            self.send_error(404)

    def _generate_lithophane(self):
        """Handle image-to-lithophane generation request."""
        try:
            payload = self._read_json()
            img_data = payload.get("image", "")
            spec_dict = payload.get("spec", {})
            res = generate_lithophane_job(img_data, spec_dict, WORKSPACE_ROOT, run_blender=True)
            self._json(res)
        except (ValueError, TypeError) as exc:
            self._json({"error": str(exc)}, 422)
        except Exception as exc:
            self._json({"error": f"Lithophane generation failed: {exc}"}, 500)

    def _run_benchmark_async(self):
        """Asynchronously dispatch benchmark execution and return job ID."""
        try:
            payload = self._read_json()
            benchmark_id = payload.get("benchmark_id", "malformed-specification")
            res = dispatch_benchmark_job(benchmark_id, WORKSPACE_ROOT)
            self._json(res, code=202)
        except ValueError as exc:
            self._json({"error": str(exc)}, 400)
        except Exception as exc:
            self._json({"error": f"Benchmark dispatch failed: {exc}"}, 500)

    def _send_bytes(self, blob: bytes, mime: str):
        self.send_response(200)
        self.send_header("Content-Type", mime)
        self.send_header("Content-Length", str(len(blob)))
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(blob)

    def _optimize(self):
        try:
            payload = self._read_json()
            printer_key = payload.get("printer_profile", "generic_04_nozzle")
            part = payload.get("part", {})
            material_key = payload.get("material_profile", part.get("material", "PLA"))

            if printer_key not in PRINTER_PROFILES:
                return self._json({"error": f"Unknown printer profile: {printer_key}", "field": "printer_profile"}, 400)
            if material_key not in MATERIAL_PROFILES:
                return self._json({"error": f"Unknown material profile: {material_key}", "field": "material_profile"}, 400)

            req_dict = {
                "part": part,
                "printer": PRINTER_PROFILES[printer_key].model_dump(),
                "material": MATERIAL_PROFILES[material_key].model_dump(),
                "layer_height_mm": payload.get("layer_height_mm"),
                "calibration": payload.get("calibration"),
            }

            req = OptimizeRequest.model_validate(req_dict)
            result = optimize_print(req)

            # Append adaptive feedback insights
            insights = job_store.get_adaptive_insights(material_key, printer_key)
            for ins in insights:
                if ins not in result.suggestions:
                    result.suggestions.append(ins)

            self._json(result.model_dump())
        except (ValueError, TypeError) as exc:
            field_name = None
            msg = str(exc)
            if "length_mm" in msg: field_name = "part.length_mm"
            elif "width_mm" in msg: field_name = "part.width_mm"
            elif "height_mm" in msg: field_name = "part.height_mm"
            elif "layer_height" in msg: field_name = "layer_height_mm"
            self._json({"error": msg, "field": field_name}, 400)
        except Exception as exc:
            self._json({"error": f"Optimization failed: {exc}"}, 500)

    def _api_generate(self):
        """JSON-based endpoint to generate CAD and return downloadable ZIP."""
        try:
            spec = self._read_json()
            backend = spec.get("backend", "openscad")
            
            with tempfile.TemporaryDirectory() as tmp:
                paths = generate_to_dir(spec, tmp, backend=backend, all_backends=False, validate=True)
                zpath = os.path.join(tmp, "out.zip")
                with zipfile.ZipFile(zpath, "w", zipfile.ZIP_DEFLATED) as z:
                    for path in paths:
                        z.write(path, os.path.basename(path))
                with open(zpath, "rb") as file:
                    blob = file.read()

                self._send_file(blob, "application/zip", "cad_artifacts.zip")
        except (ValueError, TypeError) as exc:
            self._json({"error": f"Invalid CAD specification: {exc}"}, 400)
        except Exception as exc:
            self._json({"error": f"CAD generation failed: {exc}"}, 500)

    def _form_generate(self):
        """Backwards-compatible form POST CAD generator."""
        try:
            body = self._read_body().decode("utf-8", errors="replace")
            data = {}
            for line in body.split("&"):
                if "=" in line:
                    k, v = line.split("=", 1)
                    data[urllib.parse.unquote_plus(k)] = urllib.parse.unquote_plus(v)
            
            spec_str = data.get("spec", "{}")
            spec = json.loads(spec_str)
            backend = data.get("backend", "openscad")
            
            with tempfile.TemporaryDirectory() as tmp:
                paths = generate_to_dir(spec, tmp, backend=backend, all_backends=False, validate=True)
                zpath = os.path.join(tmp, "out.zip")
                with zipfile.ZipFile(zpath, "w", zipfile.ZIP_DEFLATED) as z:
                    for path in paths:
                        z.write(path, os.path.basename(path))
                with open(zpath, "rb") as file:
                    blob = file.read()

                self._send_file(blob, "application/zip", "out.zip")
        except Exception as exc:
            self._json({"error": f"Generation failed: {exc}"}, 400)

    def _analyze_mesh(self):
        """Analyze raw mesh binary or multipart STL."""
        try:
            content_type = self.headers.get("Content-Type", "")
            raw_body = self._read_body()

            job_id = str(uuid.uuid4())[:8]
            printer_key = "generic_04_nozzle"
            material_key = "PLA"
            filename = f"mesh_{job_id}.stl"

            if "multipart/form-data" in content_type:
                boundary = content_type.split("boundary=")[1].encode()
                parts = raw_body.split(boundary)
                file_bytes = b""
                for part in parts:
                    if b'filename="' in part:
                        header_and_body = part.split(b"\r\n\r\n", 1)
                        if len(header_and_body) == 2:
                            file_bytes = header_and_body[1].rstrip(b"\r\n--")
                    elif b'name="printer_profile"' in part:
                        val = part.split(b"\r\n\r\n", 1)[1].strip().decode()
                        if val in PRINTER_PROFILES: printer_key = val
                    elif b'name="material_profile"' in part:
                        val = part.split(b"\r\n\r\n", 1)[1].strip().decode()
                        if val in MATERIAL_PROFILES: material_key = val
            else:
                file_bytes = raw_body

            if len(file_bytes) == 0:
                return self._json({"error": "No mesh file uploaded or empty binary."}, 400)

            with tempfile.NamedTemporaryFile(delete=False, suffix=".stl") as tmp:
                tmp.write(file_bytes)
                tmp_path = tmp.name

            printer = PRINTER_PROFILES[printer_key]
            material = MATERIAL_PROFILES[material_key]
            report = analyze_mesh_file(tmp_path, printer=printer, material=material, job_id=job_id)

            job_store.create_or_update_job(
                job_id=job_id,
                filename=filename,
                printer=printer_key,
                material=material_key,
                mesh_report=report
            )

            self._json(report.model_dump())
        except Exception as exc:
            self._json({"error": f"Mesh analysis error: {exc}"}, 400)

    def _repair_mesh(self):
        try:
            raw_body = self._read_body()
            with tempfile.NamedTemporaryFile(delete=False, suffix=".stl") as in_tmp:
                in_tmp.write(raw_body)
                in_path = in_tmp.name
            out_path = in_path + "_repaired.stl"
            repair_mesh_file(in_path, out_path)
            with open(out_path, "rb") as f:
                blob = f.read()
            self._send_file(blob, "application/octet-stream", "repaired_mesh.stl")
        except Exception as exc:
            self._json({"error": f"Mesh repair failed: {exc}"}, 400)

    def _optimize_orientation(self):
        try:
            raw_body = self._read_body()
            with tempfile.NamedTemporaryFile(delete=False, suffix=".stl") as tmp:
                tmp.write(raw_body)
                tmp_path = tmp.name
            rec = recommend_best_orientation(tmp_path, intent="functional")
            self._json(rec.model_dump())
        except Exception as exc:
            self._json({"error": f"Orientation optimization failed: {exc}"}, 400)

    def _slice(self):
        try:
            payload = self._read_json()
            slice_req = SliceRequest.model_validate(payload)
            printer = PRINTER_PROFILES.get(slice_req.printer_profile, PRINTER_PROFILES["generic_04_nozzle"])
            material = MATERIAL_PROFILES.get(slice_req.material_profile, MATERIAL_PROFILES["PLA"])

            # Create synthetic STL for slicing if needed
            with tempfile.NamedTemporaryFile(delete=False, suffix=".stl") as tmp:
                import trimesh
                box = trimesh.creation.box(extents=(50, 40, 20))
                box.export(tmp.name)
                tmp_stl = tmp.name

            opt_req = OptimizeRequest(
                part={"length_mm": 50, "width_mm": 40, "height_mm": 20, "material": material.name, "intent": "functional"},  # type: ignore
                printer=printer,
                material=material
            )
            opt_res = optimize_print(opt_req)
            slice_res = slice_mesh_with_slicer(tmp_stl, opt_res.slicer_settings, printer, material, slice_req.job_id)

            job_store.create_or_update_job(
                job_id=slice_req.job_id,
                printer=slice_req.printer_profile,
                material=slice_req.material_profile,
                slice_result=slice_res,
                optimization=opt_res
            )

            self._json(slice_res.model_dump())
        except Exception as exc:
            self._json({"error": f"Slicing failed: {exc}"}, 400)

    def _submit_feedback(self, job_id: str):
        try:
            payload = self._read_json()
            payload["job_id"] = job_id
            fb = JobFeedback.model_validate(payload)
            updated = job_store.record_feedback(fb)
            if not updated:
                return self._json({"error": "Job not found"}, 404)
            self._json({"status": "SUCCESS", "job": updated.model_dump()})
        except Exception as exc:
            self._json({"error": f"Feedback submission failed: {exc}"}, 400)

    def _read_json(self):
        raw = self._read_body().decode("utf-8")
        try:
            return json.loads(raw)
        except json.JSONDecodeError as exc:
            raise ValueError(f"Invalid JSON format: {exc.msg}") from exc

    def _authorized(self):
        return token_is_authorized(self.headers, self.auth_token)

    def _content_length(self, require_body=False):
        return bounded_content_length(
            self.headers, MAX_REQUEST_BODY_BYTES, require_body=require_body
        )

    def _read_body(self):
        length = self._content_length(require_body=True)
        body = self.rfile.read(length)
        if len(body) != length:
            raise ValueError("Request body ended before Content-Length bytes were received")
        return body

    def _send(self, body, mime):
        encoded = body.encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", mime)
        self.send_header("Content-Length", str(len(encoded)))
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(encoded)

    def _send_file(self, blob: bytes, mime: str, filename: str):
        self.send_response(200)
        self.send_header("Content-Type", mime)
        self.send_header("Content-Length", str(len(blob)))
        self.send_header("Content-Disposition", f'attachment; filename="{filename}"')
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(blob)

    def _json(self, obj, code=200):
        body = json.dumps(obj).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(body)

    def log_message(self, fmt, *args):
        pass


def main():
    parser = argparse.ArgumentParser(description="Unified CAD, Lithophane & Print Optimizer Server")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8080)
    parser.add_argument(
        "--auth-token",
        default=os.environ.get("BLENDER_CORE_DASHBOARD_TOKEN"),
        help="Bearer/X-Blender-Core-Token value; generated when omitted",
    )
    args = parser.parse_args()
    if args.host not in {"127.0.0.1", "localhost", "::1"}:
        parser.error("The local editor must bind to a loopback host")
    Handler.auth_token = args.auth_token or secrets.token_urlsafe(32)
    server = ThreadingHTTPServer((args.host, args.port), Handler)
    print(f"Serving at http://{args.host}:{args.port}")
    print("Mutation API token: {0}".format(Handler.auth_token))
    server.serve_forever()


if __name__ == "__main__":
    raise SystemExit(main())
