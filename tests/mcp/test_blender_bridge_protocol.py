"""Regression tests for the supported Blender bridge transport boundary."""

from __future__ import annotations

import importlib
import json
import socket
import sys
import threading
import types
import unittest

from blender_core.mcp.bridge_protocol import (
    BRIDGE_PROTOCOL,
    BridgeAuthenticationError,
    BridgeCancelledError,
    BridgeClient,
    BridgeProtocolError,
    BridgeRemoteError,
    STATUS_CANCELLED,
    STATUS_ERROR,
    STATUS_SUCCESS,
    encode_message,
    make_request,
    make_response,
    validate_response,
)


class _OneShotPeer:
    def __init__(self, response_factory):
        self.response_factory = response_factory
        self.request_line = b""
        self.socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        self.socket.bind(("127.0.0.1", 0))
        self.socket.listen(1)
        self.port = self.socket.getsockname()[1]
        self.thread = threading.Thread(target=self._serve, daemon=True)

    def __enter__(self):
        self.thread.start()
        return self

    def __exit__(self, *_args):
        self.thread.join(timeout=2)
        self.socket.close()

    def _serve(self):
        conn, _ = self.socket.accept()
        with conn:
            reader = conn.makefile("rb")
            self.request_line = reader.readline()
            request = json.loads(self.request_line.decode("utf-8"))
            conn.sendall(encode_message(self.response_factory(request)))


class BridgeClientTests(unittest.TestCase):
    def test_missing_token_fails_before_connection(self):
        client = BridgeClient(port=1, token="")
        with self.assertRaisesRegex(BridgeAuthenticationError, "BLENDER_CORE_BRIDGE_TOKEN"):
            client.call("ping")

    def test_newline_framing_shared_port_contract_and_response_correlation(self):
        def respond(request):
            return make_response(request["id"], STATUS_SUCCESS, {"pong": True})

        with _OneShotPeer(respond) as peer:
            client = BridgeClient(
                port=peer.port,
                connect_timeout=1,
                request_timeout=1,
                token="test-token",
            )
            self.addCleanup(client.close)
            self.assertEqual(client.call("ping"), {"pong": True})

        self.assertTrue(peer.request_line.endswith(b"\n"))
        request = json.loads(peer.request_line)
        self.assertEqual(request["protocol"], BRIDGE_PROTOCOL)

    def test_remote_error_is_not_returned_as_success(self):
        def respond(request):
            return make_response(
                request["id"], STATUS_ERROR,
                error={"code": "EXECUTION_ERROR", "message": "division by zero"},
            )

        with _OneShotPeer(respond) as peer:
            client = BridgeClient(
                port=peer.port,
                connect_timeout=1,
                request_timeout=1,
                token="test-token",
            )
            self.addCleanup(client.close)
            with self.assertRaisesRegex(BridgeRemoteError, "division by zero"):
                client.call("run_python", {"code": "1/0"})

    def test_mismatched_response_id_is_rejected(self):
        def respond(_request):
            return make_response("another-client:1", STATUS_SUCCESS, "wrong")

        with _OneShotPeer(respond) as peer:
            client = BridgeClient(
                port=peer.port,
                connect_timeout=1,
                request_timeout=1,
                token="test-token",
            )
            self.addCleanup(client.close)
            with self.assertRaisesRegex(BridgeProtocolError, "response id mismatch"):
                client.call("ping")


class BridgeExecutionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        finished = lambda **_kwargs: {"FINISHED"}
        cancelled = lambda **_kwargs: {"CANCELLED"}
        fake_bpy = types.SimpleNamespace(
            marker="visible",
            app=types.SimpleNamespace(
                background=False,
                timers=types.SimpleNamespace(register=lambda _callback: None),
            ),
            data=types.SimpleNamespace(objects=[]),
            context=types.SimpleNamespace(
                window_manager=types.SimpleNamespace(windows=[]),
            ),
            ops=types.SimpleNamespace(
                mesh=types.SimpleNamespace(
                    finish=finished,
                    cancel=cancelled,
                )
            ),
        )
        cls.previous_bpy = sys.modules.get("bpy")
        sys.modules["bpy"] = fake_bpy
        sys.modules.pop("blender_core.mcp.blender_bridge_server", None)
        cls.server_module = importlib.import_module(
            "blender_core.mcp.blender_bridge_server"
        )

    @classmethod
    def tearDownClass(cls):
        sys.modules.pop("blender_core.mcp.blender_bridge_server", None)
        if cls.previous_bpy is None:
            sys.modules.pop("bpy", None)
        else:
            sys.modules["bpy"] = cls.previous_bpy

    def setUp(self):
        self.server = self.server_module.BridgeServer(port=0, token="test-token")

    def test_python_function_uses_shared_execution_namespace(self):
        result = self.server._execute_method(
            "run_python", {"code": "(lambda: bpy.marker)()"}
        )
        self.assertEqual(result["output"], "visible")

    def test_python_exception_propagates_to_result_boundary(self):
        with self.assertRaises(ZeroDivisionError):
            self.server._execute_method("run_python", {"code": "1/0"})

    def test_cancelled_operator_is_failure_state(self):
        with self.assertRaises(BridgeCancelledError):
            self.server._execute_method(
                "blender_call", {"name": "mesh.cancel", "args": {}}
            )

    def test_operator_name_is_resolved_without_eval(self):
        result = self.server._execute_method(
            "blender_call", {"name": "mesh.finish", "args": {}}
        )
        self.assertEqual(result["result"], ["FINISHED"])
        with self.assertRaises(ValueError):
            self.server._execute_method(
                "blender_call", {"name": "mesh.finish()", "args": {}}
            )

    def test_server_refuses_to_start_without_token(self):
        server = self.server_module.BridgeServer(port=0, token="")
        with self.assertRaisesRegex(RuntimeError, "BLENDER_CORE_BRIDGE_TOKEN"):
            server.start()

    def test_server_rejects_an_incorrect_token_before_queueing_work(self):
        client_socket, server_socket = socket.socketpair()
        thread = threading.Thread(
            target=self.server._handle_client,
            args=(server_socket,),
            daemon=True,
        )
        thread.start()
        try:
            request = make_request(
                "wrong-token:1", "ping", auth_token="not-the-server-token"
            )
            client_socket.sendall(encode_message(request))
            with client_socket.makefile("rb") as reader:
                response = validate_response(
                    json.loads(reader.readline().decode("utf-8")),
                    "wrong-token:1",
                )
            self.assertEqual(response["status"], STATUS_ERROR)
            self.assertEqual(response["error"]["code"], "AUTHENTICATION_FAILED")
            self.assertTrue(self.server.job_queue.empty())
        finally:
            client_socket.close()
            thread.join(timeout=2)


if __name__ == "__main__":
    unittest.main()
