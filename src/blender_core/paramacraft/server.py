"""
HTTP API & Web Server for ParamaCraft Studio.
Serves the interactive 3D customizer web UI and handles live parametric CAD generation.
"""

import os
import json
import uuid
import time
import mimetypes
from http.server import HTTPServer, SimpleHTTPRequestHandler
from socketserver import ThreadingMixIn
from urllib.parse import urlparse, parse_qs
from typing import Dict, Any, Optional

import sys
from blender_core.paramacraft.catalog import TemplateCatalog
from blender_core.paramacraft.engine import ParamacraftEngine
from blender_core.paramacraft.exporter import ParamacraftExporter
from blender_core.paramacraft.slicer_bridge import ParamacraftSlicerBridge

# Ensure workspace root in path for tools package
_root_dir = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
if _root_dir not in sys.path:
    sys.path.insert(0, _root_dir)

from tools.print_opt.pipeline import PrintOptimizerPipeline

WEB_DIR = os.path.join(os.path.dirname(__file__), "web")
CACHE_DIR = os.path.join(
    os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(__file__)))),
    "scratch",
    "paramacraft_cache",
)


class ThreadedHTTPServer(ThreadingMixIn, HTTPServer):
    daemon_threads = True


class ParamacraftHandler(SimpleHTTPRequestHandler):
    """Handles API requests and static web files for ParamaCraft."""

    catalog: TemplateCatalog = None
    engine: ParamacraftEngine = None
    exporter: ParamacraftExporter = None
    slicer: ParamacraftSlicerBridge = None

    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=WEB_DIR, **kwargs)

    def _set_headers(self, content_type: str = "application/json", status: int = 200):
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        cors_origin = os.environ.get("PARAMACRAFT_CORS_ORIGIN")
        if cors_origin:
            self.send_header("Access-Control-Allow-Origin", cors_origin)
        self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type")
        self.end_headers()

    def do_OPTIONS(self):
        self._set_headers(status=200)

    def do_GET(self):
        parsed = urlparse(self.path)
        path = parsed.path

        # 1. API: List Templates
        if path == "/api/templates":
            templates = [t.to_dict() for t in self.catalog.list_templates()]
            self._set_headers()
            self.wfile.write(json.dumps({"templates": templates}).encode("utf-8"))
            return

        # 2. API: Get Template Details & Source Code
        if path.startswith("/api/templates/"):
            tmpl_id = path.replace("/api/templates/", "").strip()
            tmpl = self.catalog.get_template(tmpl_id)
            if not tmpl:
                self._set_headers(status=404)
                self.wfile.write(json.dumps({"error": "Template not found"}).encode("utf-8"))
                return

            source_path = self.catalog.get_template_source_path(tmpl_id)
            code = ""
            if source_path and os.path.exists(source_path):
                with open(source_path, "r") as f:
                    code = f.read()

            data = tmpl.to_dict()
            data["code"] = code
            self._set_headers()
            self.wfile.write(json.dumps(data).encode("utf-8"))
            return

        # 3. API: Download STL / STEP / 3MF
        if path.startswith("/api/download/"):
            rel_path = path.replace("/api/download/", "").lstrip("/")
            from blender_core.runtime.security import resolve_in_scope, WorkspacePathError
            try:
                file_path = resolve_in_scope(Path(CACHE_DIR), Path(rel_path), must_exist=True)
            except (WorkspacePathError, ValueError):
                self._set_headers(status=404)
                self.wfile.write(json.dumps({"error": "File not found"}).encode("utf-8"))
                return

            fname = os.path.basename(file_path)
            mime, _ = mimetypes.guess_type(str(file_path))
            self.send_response(200)
            self.send_header("Content-Type", mime or "application/octet-stream")
            self.send_header("Content-Disposition", f'attachment; filename="{fname}"')
            cors_origin = os.environ.get("PARAMACRAFT_CORS_ORIGIN")
            if cors_origin:
                self.send_header("Access-Control-Allow-Origin", cors_origin)
            self.end_headers()

            with open(file_path, "rb") as f:
                self.wfile.write(f.read())
            return

        # 4. API: Status
        if path == "/api/status":
            self._set_headers()
            self.wfile.write(
                json.dumps(
                    {
                        "status": "online",
                        "bambu_slicer_available": self.slicer.is_available(),
                        "templates_count": len(self.catalog.list_templates()),
                    }
                ).encode("utf-8")
            )
            return

        # Static assets fallback (index.html, style.css, app.js)
        return super().do_GET()

    def _check_auth(self) -> bool:
        required_token = os.environ.get("PARAMACRAFT_API_TOKEN")
        if not required_token:
            self._set_headers(status=500)
            self.wfile.write(json.dumps({"error": "Server configuration error: authentication not initialized."}).encode("utf-8"))
            return False
            
        auth_header = self.headers.get("Authorization", "")
        api_key = self.headers.get("X-API-Key", "")
        if auth_header == f"Bearer {required_token}" or api_key == required_token:
            return True
            
        self._set_headers(status=401)
        self.wfile.write(json.dumps({"error": "Unauthorized: invalid or missing API token"}).encode("utf-8"))
        return False

    def do_POST(self):
        if not self._check_auth():
            return

        parsed = urlparse(self.path)
        path = parsed.path

        MAX_PAYLOAD_BYTES = 10 * 1024 * 1024  # 10 MB limit
        content_length = int(self.headers.get("Content-Length", 0))
        if content_length > MAX_PAYLOAD_BYTES:
            self._set_headers(status=413)
            self.wfile.write(json.dumps({"error": "Payload Too Large: exceeds 10MB limit"}).encode("utf-8"))
            return

        body = self.rfile.read(content_length).decode("utf-8")
        payload = json.loads(body) if body else {}

        # 1. API: Generate Model

        if path == "/api/generate":
            tmpl_id = payload.get("template_id")
            params = payload.get("parameters", {})

            tmpl = self.catalog.get_template(tmpl_id)
            if not tmpl:
                self._set_headers(status=404)
                self.wfile.write(json.dumps({"error": f"Template {tmpl_id} not found"}).encode("utf-8"))
                return

            script_path = self.catalog.get_template_source_path(tmpl_id)
            os.makedirs(CACHE_DIR, exist_ok=True)

            gen_id = f"{tmpl_id}_{uuid.uuid4().hex[:8]}"
            out_stl = os.path.join(CACHE_DIR, f"{gen_id}.stl")
            out_step = os.path.join(CACHE_DIR, f"{gen_id}.step")

            result = self.engine.build_model(
                template=tmpl,
                script_path=script_path,
                parameters=params,
                output_stl_path=out_stl,
                output_step_path=out_step,
            )

            res_dict = result.to_dict()
            if result.success:
                res_dict["stl_url"] = f"/api/download/{gen_id}.stl"
                if result.step_path:
                    res_dict["step_url"] = f"/api/download/{gen_id}.step"

            self._set_headers()
            self.wfile.write(json.dumps(res_dict).encode("utf-8"))
            return

        # 2. API: Export Bambu 3MF
        if path == "/api/export/3mf":
            stl_filename = payload.get("stl_filename")
            object_name = payload.get("object_name", "paramacraft_part")
            layer_height = float(payload.get("layer_height", 0.20))
            infill_density = payload.get("infill_density", "15%")
            wall_loops = int(payload.get("wall_loops", 3))

            source_stl = os.path.join(CACHE_DIR, os.path.basename(stl_filename))
            if not os.path.exists(source_stl):
                self._set_headers(status=404)
                self.wfile.write(json.dumps({"error": "Source STL expired or not found"}).encode("utf-8"))
                return

            out_3mf_name = f"{os.path.splitext(os.path.basename(stl_filename))[0]}.3mf"
            out_3mf = os.path.join(CACHE_DIR, out_3mf_name)

            try:
                self.exporter.export_bambu_3mf(
                    source_stl=source_stl,
                    output_3mf_path=out_3mf,
                    object_name=object_name,
                    layer_height=layer_height,
                    infill_density=infill_density,
                    wall_loops=wall_loops,
                )
                self._set_headers()
                self.wfile.write(
                    json.dumps(
                        {
                            "success": True,
                            "three_mf_url": f"/api/download/{out_3mf_name}",
                            "filename": out_3mf_name,
                        }
                    ).encode("utf-8")
                )
            except Exception as e:
                self._set_headers(status=500)
                self.wfile.write(json.dumps({"error": f"3MF Export failed: {str(e)}"}).encode("utf-8"))
            return

        # 3. API: Slice on Bambu Studio
        if path == "/api/slice":
            stl_filename = payload.get("stl_filename")
            source_stl = os.path.join(CACHE_DIR, os.path.basename(stl_filename))
            if not os.path.exists(source_stl):
                self._set_headers(status=404)
                self.wfile.write(json.dumps({"error": "STL not found for slicing"}).encode("utf-8"))
                return

            metrics = self.slicer.slice(source_stl)
            self._set_headers()
            self.wfile.write(json.dumps({"slicer_metrics": metrics.to_dict()}).encode("utf-8"))
            return

        # 4. API: Save/Update Template (/edit mode)
        if path == "/api/templates/save":
            template_id = payload.get("id")
            name = payload.get("name")
            engine = payload.get("engine", "openscad")
            code = payload.get("code", "")
            description = payload.get("description", "")
            category = payload.get("category", "Custom")
            tags = payload.get("tags", ["custom"])

            try:
                meta = self.catalog.save_template(
                    template_id=template_id,
                    name=name,
                    engine=engine,
                    code=code,
                    description=description,
                    category=category,
                    tags=tags,
                )
                self._set_headers()
                self.wfile.write(json.dumps({"success": True, "template": meta.to_dict()}).encode("utf-8"))
            except Exception as e:
                self._set_headers(status=500)
                self.wfile.write(json.dumps({"error": f"Failed to save template: {str(e)}"}).encode("utf-8"))
            return

        # 5. API: Stateless HTTP Fallback (JSON-RPC)
        if path == "/api/rpc":
            method = payload.get("method")
            rpc_params = payload.get("params", {})
            try:
                if method == "generate":
                    tmpl_id = rpc_params.get("template_id")
                    tmpl = self.catalog.get_template(tmpl_id)
                    if not tmpl:
                        raise ValueError(f"Template {tmpl_id} not found")
                    script_path = self.catalog.get_template_source_path(tmpl_id)
                    os.makedirs(CACHE_DIR, exist_ok=True)
                    gen_id = f"{tmpl_id}_{uuid.uuid4().hex[:8]}"
                    out_stl = os.path.join(CACHE_DIR, f"{gen_id}.stl")
                    result = self.engine.build_model(
                        template=tmpl,
                        script_path=script_path,
                        parameters=rpc_params.get("parameters", {}),
                        output_stl_path=out_stl,
                    )
                    self._set_headers()
                    self.wfile.write(json.dumps({"result": result.to_dict()}).encode("utf-8"))
                else:
                    self._set_headers(status=400)
                    self.wfile.write(json.dumps({"error": f"Method {method} not supported in stateless fallback"}).encode("utf-8"))
            except ValueError as e:
                self._set_headers(status=400)
                self.wfile.write(json.dumps({"error": str(e)}).encode("utf-8"))
            except Exception as e:
                self._set_headers(status=500)
                self.wfile.write(json.dumps({"error": f"RPC Execution failed: {str(e)}"}).encode("utf-8"))
            return

        self._set_headers(status=404)
        self.wfile.write(json.dumps({"error": "Endpoint not found"}).encode("utf-8"))


def start_server(port: int = 8766, host: Optional[str] = None):
    """Launches the ParamaCraft Web Studio Server bound to localhost by default."""
    if "PARAMACRAFT_API_TOKEN" not in os.environ:
        os.environ["PARAMACRAFT_API_TOKEN"] = str(uuid.uuid4())
        print(f"🔒 Auto-generated secure API token: {os.environ['PARAMACRAFT_API_TOKEN']}")
        print(f"   (Pass this via X-API-Key header or Authorization: Bearer)")

    target_host = host or os.environ.get("PARAMACRAFT_HOST", "127.0.0.1")
    os.makedirs(CACHE_DIR, exist_ok=True)
    os.makedirs(WEB_DIR, exist_ok=True)

    catalog = TemplateCatalog()
    engine = ParamacraftEngine()
    exporter = ParamacraftExporter()
    slicer = ParamacraftSlicerBridge()

    ParamacraftHandler.catalog = catalog
    ParamacraftHandler.engine = engine
    ParamacraftHandler.exporter = exporter
    ParamacraftHandler.slicer = slicer

    server = ThreadedHTTPServer((target_host, port), ParamacraftHandler)
    print(f"==================================================")
    print(f"🚀 ParamaCraft Web Studio running at http://{target_host}:{port}")

    print(f"🎨 Customizer & Template Editor ready")
    print(f"🖨️ Bambu Lab P1S Slicer Bridge: {'READY' if slicer.is_available() else 'UNAVAILABLE'}")
    print(f"==================================================")

    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nStopping ParamaCraft server...")
        server.server_close()


if __name__ == "__main__":
    start_server()
