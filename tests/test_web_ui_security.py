"""HTTP boundary regressions for the optional developer dashboard."""

from __future__ import annotations

import io
import json
import base64
from pathlib import Path

import pytest

from scripts import web_ui


class CaptureHandler(web_ui.Handler):
    def __init__(self, method, path, body=b"", headers=None):
        self.command = method
        self.path = path
        self.headers = headers or {}
        self.rfile = io.BytesIO(body)
        self.wfile = io.BytesIO()
        self.status = None
        self.response_headers = {}

    def send_response(self, code, _message=None):
        self.status = code

    def send_header(self, name, value):
        self.response_headers[name] = value

    def end_headers(self):
        pass

    def send_error(self, code, _message=None, _explain=None):
        self.status = code


@pytest.fixture
def dashboard_roots(tmp_path, monkeypatch):
    static_root = tmp_path / "frontend" / "dist"
    artifacts_root = tmp_path / "artifacts"
    static_root.mkdir(parents=True)
    artifacts_root.mkdir()
    (static_root / "index.html").write_text("dashboard-index", encoding="utf-8")
    (static_root / "app.js").write_text("safe-static", encoding="utf-8")
    (artifacts_root / "safe.txt").write_text("safe-artifact", encoding="utf-8")
    (tmp_path / "outside.txt").write_text("outside-secret", encoding="utf-8")

    monkeypatch.setattr(web_ui, "WORKSPACE_ROOT", tmp_path)
    monkeypatch.setattr(web_ui, "FRONTEND_DIST_ROOT", static_root.resolve())
    monkeypatch.setattr(web_ui, "ARTIFACTS_ROOT", artifacts_root.resolve())
    monkeypatch.setattr(web_ui, "MAX_REQUEST_BODY_BYTES", 64)
    monkeypatch.setattr(web_ui.Handler, "auth_token", "test-token")

    yield


def request(method, path, body=b"", headers=None):
    request_headers = dict(headers or {})
    if body and "Content-Length" not in request_headers:
        request_headers["Content-Length"] = str(len(body))
    handler = CaptureHandler(method, path, body=body, headers=request_headers)
    if method == "GET":
        handler.do_GET()
    elif method == "POST":
        handler.do_POST()
    else:  # pragma: no cover - helper is intentionally narrow.
        raise AssertionError("unsupported test method")
    return handler.status, handler.wfile.getvalue()


def test_static_and_artifact_roots_reject_traversal(dashboard_roots):
    status, body = request("GET", "/app.js")
    assert status == 200
    assert body == b"safe-static"

    status, body = request("GET", "/artifacts/safe.txt")
    assert status == 200
    assert body == b"safe-artifact"

    status, body = request("GET", "/%2e%2e/outside.txt")
    assert status == 404
    assert b"outside-secret" not in body

    status, body = request("GET", "/artifacts/%2e%2e/outside.txt")
    assert status == 404
    assert b"outside-secret" not in body


def test_lithophane_task_artifacts_require_token(dashboard_roots):
    private = web_ui.ARTIFACTS_ROOT / "litho_fixture" / "rev1"
    private.mkdir(parents=True)
    (private / "source_image.png").write_bytes(b"private-photo")
    (private / "lithophane_model.stl").write_bytes(b"private-model")
    for filename in ("source_image.png", "lithophane_model.stl"):
        path = f"/artifacts/litho_fixture/rev1/{filename}"
        status, body = request("GET", path)
        assert status == 401
        assert b"private-" not in body
        status, body = request("GET", path, headers={"X-Blender-Core-Token": "test-token"})
        assert status == 200
        assert body.startswith(b"private-")
    status, body = request("GET", "/artifacts/safe/../litho_fixture/rev1/source_image.png")
    assert status == 401
    assert b"private-photo" not in body

    status, body = request("GET", "/api/repo/artifacts")
    assert status == 200
    assert b"litho_fixture" not in body
    status, body = request("GET", "/api/repo/artifacts", headers={"X-Blender-Core-Token": "test-token"})
    assert status == 200
    assert b"litho_fixture" in body

def test_mutation_routes_require_token(dashboard_roots):
    status, _ = request(
        "POST",
        "/api/repo/benchmarks/run",
        body=b'{}',
        headers={"Content-Type": "application/json"},
    )
    assert status == 401


def test_oversized_body_rejected_before_read(dashboard_roots):
    status, body = request(
        "POST",
        "/api/repo/benchmarks/run",
        headers={
            "Content-Type": "application/json",
            "Content-Length": "65",
            "X-Blender-Core-Token": "test-token",
        },
    )
    assert status == 413
    assert b"exceeds" in body


def test_modeling_requires_auth_and_rejects_unknown_actions(dashboard_roots):
    assert request('POST','/api/modeling/snapshot',body=b'{}')[0] == 401
    status,_=request('POST','/api/modeling/arbitrary_python',body=b'{}',headers={'X-Blender-Core-Token':'test-token'})
    assert status == 404


def test_modeling_reports_disconnection_and_stale_conflicts(dashboard_roots, monkeypatch):
    from blender_core.mcp.bridge_protocol import BridgeConnectionError, BridgeRemoteError
    class BrokenClient:
        error=BridgeConnectionError('Blender disconnected')
        closed=False
        def call(self,*args): raise self.error
        def close(self): self.closed=True
    client=BrokenClient()
    monkeypatch.setattr(web_ui,'BridgeClient',lambda **kwargs:client)
    headers={'X-Blender-Core-Token':'test-token'}
    status,body=request('POST','/api/modeling/snapshot',body=b'{}',headers=headers)
    assert status == 503 and b'blocked' in body and client.closed
    client.error=BridgeRemoteError('Stale scene revision; refresh and select again')
    status,body=request('POST','/api/modeling/plan',body=b'{}',headers=headers)
    assert status == 409 and b'Stale' in body


def test_modeling_rejects_nonobject_payload(dashboard_roots):
    status,_=request('POST','/api/modeling/plan',body=b'[]',headers={'X-Blender-Core-Token':'test-token'})
    assert status == 422


def test_build123d_portal_build_and_comment_route(dashboard_roots, monkeypatch):
    pytest.importorskip("build123d")
    monkeypatch.setattr(web_ui, "MAX_REQUEST_BODY_BYTES", 1024 * 1024)
    headers = {
        "Content-Type": "application/json",
        "X-Blender-Core-Token": "test-token",
    }
    status, body = request(
        "POST",
        "/api/build123d/build",
        body=json.dumps(
            {
                "technique": "box",
                "dimensions_mm": [20, 30, 40],
                "description": "HTTP build123d fixture",
            }
        ).encode(),
        headers=headers,
    )
    assert status == 200
    built = json.loads(body)
    scene = built["scene"]
    obj = scene["objects"][0]
    status, body = request(
        "POST",
        "/api/build123d/comment",
        body=json.dumps(
            {
                "task_id": built["task_id"],
                "revision": scene["revision"],
                "instruction": "Widen this region",
                "selection": {
                    "type": "surface",
                    "coordinate_space": "BUILD123D_WORLD_MM_Z_UP",
                    "object_id": obj["id"],
                    "triangle_index": 0,
                    "barycentric": [1 / 3, 1 / 3, 1 / 3],
                    "radius_mm": 50,
                },
            }
        ).encode(),
        headers=headers,
    )
    assert status == 200
    assert json.loads(body)["scene"]["annotations"][0]["kind"] == "spatial_comment"


def test_user_model_upload_route_requires_auth_and_returns_viewer_scene(dashboard_roots, monkeypatch):
    import trimesh

    monkeypatch.setattr(web_ui, "MAX_REQUEST_BODY_BYTES", 1024 * 1024)
    status, body = request("GET", "/api/user-model/limits")
    assert status == 200
    from blender_core.user_model_backend import MAX_SOURCE_BYTES
    assert json.loads(body)["max_upload_bytes"] == MAX_SOURCE_BYTES
    source = io.BytesIO()
    trimesh.creation.box(extents=[10, 10, 10]).export(source, file_type="stl")
    headers = {
        "Content-Type": "application/json",
        "X-Blender-Core-Token": "test-token",
    }
    payload = {
        "filename": "uploaded.stl",
        "data_base64": base64.b64encode(source.getvalue()).decode("ascii"),
        "scale_to_mm": 1,
    }
    status, body = request(
        "POST",
        "/api/user-model/upload",
        body=json.dumps(payload).encode(),
        headers=headers,
    )
    assert status == 200
    uploaded = json.loads(body)
    assert uploaded["scene"]["capabilities"]["user_model_upload"] is True
    assert uploaded["scene"]["objects"][0]["editable"] is True
    artifact_path = uploaded["artifact"]["url"]
    assert request("GET", artifact_path)[0] == 401
    assert request("GET", artifact_path, headers=headers)[0] == 200
    assert request("POST", "/api/user-model/upload", body=b"{}", headers={})[0] == 401
    assert request("POST", "/api/user-model/unknown", body=b"{}", headers=headers)[0] == 404


def test_launch_session_requires_valid_local_auth(dashboard_roots):
    assert request('GET', '/api/session')[0] == 401
    assert request('GET', '/api/session', headers={'X-Blender-Core-Token': 'wrong'})[0] == 401
    status, body = request('GET', '/api/session', headers={'X-Blender-Core-Token': 'test-token'})
    assert status == 200
    assert json.loads(body) == {'application': 'blender-core', 'authenticated': True}
    assert b'test-token' not in body
    assert request('GET', '/api/session', headers={'Host': 'example.com', 'X-Blender-Core-Token': 'test-token'})[0] == 403
