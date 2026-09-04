#!/usr/bin/env python3
"""Unified web server for CAD generation, mesh analysis, and print optimization."""
import argparse
import io
import json
import os
import sys
import tempfile
import uuid
import zipfile
from http.server import HTTPServer, BaseHTTPRequestHandler
import urllib.parse


root = os.path.dirname(os.path.abspath(__file__))
src = os.path.join(os.path.dirname(root), "src")
tools_path = os.path.join(os.path.dirname(root), "tools")
sys.path.insert(0, os.path.dirname(root))
sys.path.insert(0, src)
sys.path.insert(0, tools_path)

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
  <script>
    document.getElementById('genForm').onsubmit = async (e) => {
      e.preventDefault();
      try {
        const spec = JSON.parse(document.getElementById('specInput').value);
        const res = await fetch('/api/generate', {
          method: 'POST',
          headers: {'Content-Type': 'application/json'},
          body: JSON.stringify(spec)
        });
        if (!res.ok) {
          const err = await res.json();
          alert('Error: ' + JSON.stringify(err));
          return;
        }
        const blob = await res.blob();
        const url = window.URL.createObjectURL(blob);
        const a = document.createElement('a');
        a.href = url;
        a.download = 'cad_artifacts.zip';
        a.click();
      } catch (err) {
        alert('Invalid JSON: ' + err.message);
      }
    };
  </script>
</body>
</html>
"""


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        parsed = urllib.parse.urlparse(self.path)
        path = parsed.path
        query = urllib.parse.parse_qs(parsed.query)

        if path == "/":
            self._send(INDEX_HTML, "text/html")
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
        else:
            self.send_error(404)

    def do_POST(self):
        parsed = urllib.parse.urlparse(self.path)
        path = parsed.path

        if path == "/api/optimize":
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
        elif path.startswith("/api/jobs/") and path.endswith("/feedback"):
            job_id = path[len("/api/jobs/"): -len("/feedback")]
            return self._submit_feedback(job_id)
        else:
            self.send_error(404)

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
            length = int(self.headers.get("Content-Length", 0))
            body = self.rfile.read(length).decode("utf-8", errors="replace")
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
            length = int(self.headers.get("Content-Length", 0))
            raw_body = self.rfile.read(length)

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
            length = int(self.headers.get("Content-Length", 0))
            raw_body = self.rfile.read(length)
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
            length = int(self.headers.get("Content-Length", 0))
            raw_body = self.rfile.read(length)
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
        length = int(self.headers.get("Content-Length", 0))
        if length <= 0:
            raise ValueError("Request body is required.")
        raw = self.rfile.read(length).decode("utf-8")
        try:
            return json.loads(raw)
        except json.JSONDecodeError as exc:
            raise ValueError(f"Invalid JSON format: {exc.msg}") from exc

    def _send(self, body, mime):
        encoded = body.encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", mime)
        self.send_header("Content-Length", str(len(encoded)))
        self.end_headers()
        self.wfile.write(encoded)

    def _send_file(self, blob: bytes, mime: str, filename: str):
        self.send_response(200)
        self.send_header("Content-Type", mime)
        self.send_header("Content-Length", str(len(blob)))
        self.send_header("Content-Disposition", f'attachment; filename="{filename}"')
        self.end_headers()
        self.wfile.write(blob)

    def _json(self, obj, code=200):
        body = json.dumps(obj).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, fmt, *args):
        pass


def main():
    parser = argparse.ArgumentParser(description="Unified CAD & Print Optimizer Server")
    parser.add_argument("--port", type=int, default=8080)
    args = parser.parse_args()
    server = HTTPServer(("", args.port), Handler)
    print(f"Serving at http://localhost:{args.port}")
    server.serve_forever()


if __name__ == "__main__":
    raise SystemExit(main())
