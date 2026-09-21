"""Actual dashboard -> authenticated MCP bridge -> isolated Blender integration."""

import json
import os
from pathlib import Path
import subprocess
import tempfile
import threading
import time
import urllib.request
import urllib.error
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from http.server import ThreadingHTTPServer
from scripts import web_ui
from blender_core.mcp.bridge_protocol import BridgeClient

root = Path(__file__).resolve().parents[1]
with tempfile.TemporaryDirectory(prefix="blender-core-http-") as directory:
    path = Path(directory)
    script = path / "server.py"
    script.write_text(f"""
import sys,time,bpy
sys.path.insert(0,{str(root/'src')!r})
from blender_core.mcp.blender_bridge_server import BridgeServer
bpy.ops.object.select_all(action='SELECT');bpy.ops.object.delete(use_global=False)
bpy.context.scene.unit_settings.scale_length=.001
bpy.ops.mesh.primitive_grid_add(x_subdivisions=10,y_subdivisions=10,size=20)
bpy.context.object.name='HTTP fixture'
server=BridgeServer(port=19877,token='isolated-test-token')
server.start()
from pathlib import Path
Path({str(path/'ready')!r}).touch()
while not Path({str(path/'stop')!r}).exists():
    server._process_queue();time.sleep(.01)
server.stop()
""")
    with (path / "blender.log").open("w") as log:
        process = subprocess.Popen(
            [
                "blender",
                "-b",
                "--factory-startup",
                "--python-exit-code",
                "1",
                "--python",
                str(script),
            ],
            stdout=log,
            stderr=log,
        )
        server = None
        try:
            deadline = time.monotonic() + 20
            while not (path / "ready").exists():
                if process.poll() is not None or time.monotonic() > deadline:
                    raise RuntimeError((path / "blender.log").read_text())
                time.sleep(0.05)
            web_ui.BridgeClient = lambda **kwargs: BridgeClient(
                port=19877, token="isolated-test-token", **kwargs
            )
            web_ui.Handler.auth_token = "http-test-token"
            server = ThreadingHTTPServer(("127.0.0.1", 0), web_ui.Handler)
            thread = threading.Thread(target=server.serve_forever, daemon=True)
            thread.start()
            base = f"http://127.0.0.1:{server.server_port}/api/modeling/"

            def call(action, data, auth=True):
                headers = {"Content-Type": "application/json"}
                if auth:
                    headers["X-Blender-Core-Token"] = "http-test-token"
                req = urllib.request.Request(
                    base + action, data=json.dumps(data).encode(), headers=headers
                )
                try:
                    with urllib.request.urlopen(req, timeout=120) as response:
                        return response.status, json.load(response)
                except urllib.error.HTTPError as exc:
                    return exc.code, json.load(exc)

            assert call("snapshot", {}, False)[0] == 401
            status, scene = call("snapshot", {})
            assert status == 200, scene
            assert scene["objects"][0]["name"] == "HTTP fixture"
            request = dict(
                revision=scene["revision"],
                instruction="Offset patch",
                operation=dict(type="surface_offset", distance_mm=0.3),
                selection=dict(
                    type="surface",
                    coordinate_space="BLENDER_WORLD_MM_Z_UP",
                    object_id=scene["objects"][0]["id"],
                    triangle_index=80,
                    barycentric=[1 / 3] * 3,
                    radius_mm=5,
                ),
            )
            status, annotated = call("annotate", request)
            assert status == 200, annotated
            status, preview = call(
                "apply",
                dict(
                    request=request,
                    plan_id=annotated["plan"]["plan_id"],
                    confirm=True,
                    confirm_broad=True,
                ),
            )
            assert status == 200, preview
            assert preview["checkpoint"]["validation"]["preservation"] == "PASS"
            assert call("plan", request)[0] == 409
            status, restored = call("undo", dict(revision=preview["scene"]["revision"]))
            assert status == 200, restored
            assert restored["revision"] == scene["revision"]
            assert len(restored["annotations"]) == 1
            status, plan = call(
                "build_plan",
                dict(
                    description="HTTP cylinder",
                    technique="cylinder",
                    dimensions_mm=[10, 10, 20],
                ),
            )
            assert status == 200, plan
            status, built = call(
                "build",
                dict(
                    revision=restored["revision"], plan=plan, confirm_assumptions=True
                ),
            )
            assert status == 200, built
            assert built["checkpoint"]["validation"]["dimensions"] == "PASS"
            assert built["checkpoint"]["render"]["png"].startswith(
                "data:image/png;base64,"
            )
            status, restored = call("undo", dict(revision=built["scene"]["revision"]))
            assert status == 200, restored
            assert restored["revision"] == scene["revision"]
            print(
                "HTTP_INTEGRATION_PASS: auth, actual preview, annotation, localized edit, stale conflict, preservation, undo, plan/build/render through supported bridge"
            )
        finally:
            if server:
                server.shutdown()
                server.server_close()
            (path / "stop").touch()
            try:
                process.wait(timeout=10)
            except subprocess.TimeoutExpired:
                process.terminate()
                process.wait(timeout=5)
            if process.returncode:
                print((path / "blender.log").read_text())
