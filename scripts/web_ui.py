#!/usr/bin/env python3
"""Minimal web UI for Phase D generation, export, and print optimization."""
import argparse
import json
import os
import sys
import tempfile
import zipfile
from http.server import HTTPServer, BaseHTTPRequestHandler

root = os.path.dirname(os.path.abspath(__file__))
src = os.path.join(os.path.dirname(root), "src")
sys.path.insert(0, os.path.dirname(root))
sys.path.insert(0, src)

from blender_core.codegen import generate_to_dir
from optimizer.models import OptimizeRequest
from optimizer.profiles import MATERIAL_PROFILES, PRINTER_PROFILES
from optimizer.rules import optimize_print

INDEX = """<!doctype html><html><head><meta charset="utf-8"><title>Phase D UI</title>
<style>body{font-family:system-ui,sans-serif;max-width:800px;margin:2rem auto}label{display:block;margin:.5rem 0}textarea{width:100%;min-height:220px}button{margin-top:1rem;padding:.5rem 1rem}</style>
</head><body><h1>Phase D – Generate CAD</h1>
<form id="gen"><label>PartSpec JSON<textarea name="spec" required></textarea></label>
<label>Backend<select name="backend"><option>openscad</option><option>build123d</option><option>blender</option><option>fusion</option></select></label>
<button type="submit">Generate</button></form>
<pre id="out"></pre>
<script>
document.getElementById('gen').onsubmit=async e=>{e.preventDefault();const fd=new FormData(e.target),r=await fetch('/generate',{method:'POST',body:fd});const j=await r.json();document.getElementById('out').textContent=JSON.stringify(j,null,2)};
</script>
</body></html>
"""


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path == "/":
            self._send(INDEX, "text/html")
        elif self.path == "/api/printers":
            self._json({"printers": self._model_dict(PRINTER_PROFILES)})
        elif self.path == "/api/materials":
            self._json({"materials": self._model_dict(MATERIAL_PROFILES)})
        else:
            self.send_error(404)

    def do_POST(self):
        if self.path == "/api/optimize":
            return self._optimize()

        if self.path == "/generate":
            length = int(self.headers.get("Content-Length", 0))
            body = self.rfile.read(length).decode()
            data = {}
            for line in body.splitlines():
                if "=" in line:
                    k, v = line.split("=", 1)
                    data[k] = v.replace("+", " ")
            try:
                spec = json.loads(data.get("spec", "{}"))
            except Exception as exc:
                return self._json({"error": f"Invalid JSON: {exc}"}, 400)
            backend = data.get("backend", "openscad")
            with tempfile.TemporaryDirectory() as tmp:
                paths = generate_to_dir(spec, tmp, backend=backend, all_backends=False, validate=True)
                zpath = os.path.join(tmp, "out.zip")
                with zipfile.ZipFile(zpath, "w", zipfile.ZIP_DEFLATED) as z:
                    for path in paths:
                        z.write(path, os.path.basename(path))
                with open(zpath, "rb") as file:
                    blob = file.read()
                self.send_response(200)
                self.send_header("Content-Type", "application/zip")
                self.send_header("Content-Length", str(len(blob)))
                self.end_headers()
                self.wfile.write(blob)
            return

        self.send_error(404)

    def _optimize(self):
        try:
            payload = self._read_json()
            printer_key = payload.pop("printer_profile", "generic_04_nozzle")
            material_key = payload.pop("material_profile", None)
            part = payload.get("part", {})
            material_key = material_key or part.get("material")

            if printer_key not in PRINTER_PROFILES:
                return self._json({"error": f"Unknown printer profile: {printer_key}"}, 400)
            if material_key not in MATERIAL_PROFILES:
                return self._json({"error": f"Unknown material profile: {material_key}"}, 400)

            payload["printer"] = PRINTER_PROFILES[printer_key].model_dump()
            payload["material"] = MATERIAL_PROFILES[material_key].model_dump()
            result = optimize_print(OptimizeRequest.model_validate(payload))
            self._json(result.model_dump())
        except (TypeError, ValueError) as exc:
            self._json({"error": str(exc)}, 400)
        except Exception as exc:
            self._json({"error": f"Optimization failed: {exc}"}, 400)

    def _read_json(self):
        length = int(self.headers.get("Content-Length", 0))
        if length <= 0:
            raise ValueError("Request body is required.")
        try:
            return json.loads(self.rfile.read(length).decode("utf-8"))
        except json.JSONDecodeError as exc:
            raise ValueError(f"Invalid JSON: {exc.msg}") from exc

    @staticmethod
    def _model_dict(profiles):
        return {key: profile.model_dump() for key, profile in profiles.items()}

    def _send(self, body, mime):
        encoded = body.encode()
        self.send_response(200)
        self.send_header("Content-Type", mime)
        self.send_header("Content-Length", str(len(encoded)))
        self.end_headers()
        self.wfile.write(encoded)

    def _json(self, obj, code=200):
        body = json.dumps(obj).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, fmt, *args):
        pass


def main():
    parser = argparse.ArgumentParser(description="Phase D minimal web UI")
    parser.add_argument("--port", type=int, default=8080)
    args = parser.parse_args()
    server = HTTPServer(("", args.port), Handler)
    print(f"Serving at http://localhost:{args.port}")
    server.serve_forever()


if __name__ == "__main__":
    raise SystemExit(main())
