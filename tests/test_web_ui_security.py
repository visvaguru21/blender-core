"""HTTP boundary regressions for the optional developer dashboard."""

from __future__ import annotations

import io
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
