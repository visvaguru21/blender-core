#!/usr/bin/env python3
"""Minimal web UI for Phase D generation, export, and zip."""
import argparse
import json
import os
import sys
import tempfile
import zipfile
from http.server import HTTPServer, BaseHTTPRequestHandler
from pathlib import Path

# Add src to path
root = os.path.dirname(os.path.abspath(__file__))
src = os.path.join(os.path.dirname(root), "src")
sys.path.insert(0, os.path.dirname(root))
sys.path.insert(0, src)

from blender_core.codegen import generate_to_dir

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
        else:
            self.send_error(404)
    def do_POST(self):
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
                    for p in paths:
                        z.write(p, os.path.basename(p))
                with open(zpath, "rb") as f:
                    blob = f.read()
                self.send_response(200)
                self.send_header("Content-Type", "application/zip")
                self.send_header("Content-Length", str(len(blob)))
                self.end_headers()
                self.wfile.write(blob)
            return
        self.send_error(404)
    def _send(self, body, mime):
        self.send_response(200)
        self.send_header("Content-Type", mime)
        self.send_header("Content-Length", str(len(body.encode())))
        self.end_headers()
        self.wfile.write(body.encode())
    def _json(self, obj, code=200):
        body = json.dumps(obj)
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body.encode())))
        self.end_headers()
        self.wfile.write(body.encode())
    def log_message(self, fmt, *args): pass

def main():
    p = argparse.ArgumentParser(description="Phase D minimal web UI")
    p.add_argument("--port", type=int, default=8080)
    args = p.parse_args()
    server = HTTPServer(("", args.port), Handler)
    print(f"Serving at http://localhost:{args.port}")
    server.serve_forever()

if __name__ == "__main__":
    raise SystemExit(main())
