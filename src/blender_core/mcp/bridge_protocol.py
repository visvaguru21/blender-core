"""Versioned transport contract shared by the Blender bridge and MCP client.

The bridge is a trusted-local code-execution boundary, not a sandbox.  This
module deliberately contains no Blender or MCP imports so framing, correlation,
timeouts, and error mapping can be tested in an ordinary Python process.
"""

from __future__ import annotations

import json
import os
import socket
import threading
import uuid
from typing import Any, Dict, Optional


BRIDGE_HOST = "127.0.0.1"
BRIDGE_PORT = 9877
BRIDGE_PROTOCOL = "blender-core.bridge.v1"
BRIDGE_TOKEN_ENV = "BLENDER_CORE_BRIDGE_TOKEN"
DEFAULT_CONNECT_TIMEOUT_SECONDS = 3.0
DEFAULT_REQUEST_TIMEOUT_SECONDS = 30.0
MAX_MESSAGE_BYTES = 4 * 1024 * 1024

STATUS_SUCCESS = "success"
STATUS_ERROR = "error"
STATUS_CANCELLED = "cancelled"
RESPONSE_STATUSES = {STATUS_SUCCESS, STATUS_ERROR, STATUS_CANCELLED}


class BridgeError(RuntimeError):
    """Base class for local bridge failures."""


class BridgeProtocolError(BridgeError):
    """Raised when a peer violates the versioned message contract."""


class BridgeConnectionError(BridgeError):
    """Raised when the local bridge cannot be reached or disconnects."""


class BridgeTimeoutError(BridgeError):
    """Raised when connection or response waits exceed their bound."""


class BridgeRemoteError(BridgeError):
    """Raised when Blender reports an execution failure."""

    def __init__(self, message: str, code: str = "REMOTE_ERROR") -> None:
        super().__init__(message)
        self.code = code


class BridgeCancelledError(BridgeRemoteError):
    """Raised when a Blender operator reports cancellation."""


class BridgeAuthenticationError(BridgeError):
    """Raised when the trusted-local bridge token is missing or rejected."""


def make_request(
    request_id: str,
    method: str,
    params: Optional[Dict[str, Any]] = None,
    auth_token: Optional[str] = None,
) -> Dict[str, Any]:
    if not request_id:
        raise BridgeProtocolError("request id is required")
    if not isinstance(method, str) or not method:
        raise BridgeProtocolError("method must be a non-empty string")
    if params is not None and not isinstance(params, dict):
        raise BridgeProtocolError("params must be an object")
    return {
        "protocol": BRIDGE_PROTOCOL,
        "id": request_id,
        "method": method,
        "params": params or {},
        "auth": auth_token,
    }


def validate_request(value: Any) -> Dict[str, Any]:
    if not isinstance(value, dict):
        raise BridgeProtocolError("request must be an object")
    if value.get("protocol") != BRIDGE_PROTOCOL:
        raise BridgeProtocolError("unsupported bridge protocol")
    request_id = value.get("id")
    method = value.get("method")
    params = value.get("params", {})
    if not isinstance(request_id, str) or not request_id:
        raise BridgeProtocolError("request id must be a non-empty string")
    if not isinstance(method, str) or not method:
        raise BridgeProtocolError("method must be a non-empty string")
    if not isinstance(params, dict):
        raise BridgeProtocolError("params must be an object")
    if value.get("auth") is not None and not isinstance(value.get("auth"), str):
        raise BridgeProtocolError("auth must be a string or null")
    return value


def make_response(
    request_id: Optional[str],
    status: str,
    result: Any = None,
    error: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    if status not in RESPONSE_STATUSES:
        raise BridgeProtocolError("invalid response status: {0}".format(status))
    response = {
        "protocol": BRIDGE_PROTOCOL,
        "id": request_id,
        "status": status,
    }
    if status == STATUS_SUCCESS:
        response["result"] = result
    else:
        response["error"] = error or {
            "code": "CANCELLED" if status == STATUS_CANCELLED else "REMOTE_ERROR",
            "message": "Operation cancelled" if status == STATUS_CANCELLED else "Bridge operation failed",
        }
    return response


def validate_response(value: Any, expected_id: str) -> Dict[str, Any]:
    if not isinstance(value, dict):
        raise BridgeProtocolError("response must be an object")
    if value.get("protocol") != BRIDGE_PROTOCOL:
        raise BridgeProtocolError("unsupported bridge response protocol")
    if value.get("id") != expected_id:
        raise BridgeProtocolError(
            "response id mismatch: expected {0!r}, got {1!r}".format(
                expected_id, value.get("id")
            )
        )
    status = value.get("status")
    if status not in RESPONSE_STATUSES:
        raise BridgeProtocolError("response has invalid status")
    if status != STATUS_SUCCESS:
        error = value.get("error")
        if not isinstance(error, dict) or not error.get("message"):
            raise BridgeProtocolError("failed response must include an error object")
    return value


def encode_message(value: Dict[str, Any]) -> bytes:
    payload = json.dumps(value, separators=(",", ":"), ensure_ascii=False).encode("utf-8")
    if len(payload) + 1 > MAX_MESSAGE_BYTES:
        raise BridgeProtocolError("bridge message exceeds size limit")
    return payload + b"\n"


class BridgeClient:
    """One serialized, correlated connection to the local Blender bridge.

    Calls are never retried automatically because a timed-out scene mutation may
    still complete inside Blender.  A caller can reconnect and inspect state
    before deciding whether another mutation is safe.
    """

    def __init__(
        self,
        host: str = BRIDGE_HOST,
        port: int = BRIDGE_PORT,
        connect_timeout: float = DEFAULT_CONNECT_TIMEOUT_SECONDS,
        request_timeout: float = DEFAULT_REQUEST_TIMEOUT_SECONDS,
        token: Optional[str] = None,
    ) -> None:
        self.host = host
        self.port = port
        self.connect_timeout = connect_timeout
        self.request_timeout = request_timeout
        self.token = token if token is not None else os.environ.get(BRIDGE_TOKEN_ENV)
        self.conn: Optional[socket.socket] = None
        self._reader = None
        self._counter = 0
        self._client_id = uuid.uuid4().hex
        self._lock = threading.Lock()

    def connect(self) -> None:
        if self.conn is not None:
            return
        try:
            conn = socket.create_connection(
                (self.host, self.port), timeout=self.connect_timeout
            )
            conn.settimeout(self.request_timeout)
            reader = conn.makefile("rb")
        except socket.timeout as exc:
            raise BridgeTimeoutError("Timed out connecting to Blender bridge") from exc
        except OSError as exc:
            raise BridgeConnectionError(
                "Unable to connect to Blender bridge at {0}:{1}: {2}".format(
                    self.host, self.port, exc
                )
            ) from exc
        self.conn = conn
        self._reader = reader

    def close(self) -> None:
        reader, conn = self._reader, self.conn
        self._reader = None
        self.conn = None
        if reader is not None:
            try:
                reader.close()
            except OSError:
                pass
        if conn is not None:
            try:
                conn.close()
            except OSError:
                pass

    def call(self, method: str, params: Optional[Dict[str, Any]] = None) -> Any:
        with self._lock:
            if not self.token:
                raise BridgeAuthenticationError(
                    "Set {0} for both the MCP client and Blender bridge".format(
                        BRIDGE_TOKEN_ENV
                    )
                )
            self.connect()
            self._counter += 1
            request_id = "{0}:{1}".format(self._client_id, self._counter)
            request = make_request(request_id, method, params, auth_token=self.token)
            try:
                assert self.conn is not None and self._reader is not None
                self.conn.sendall(encode_message(request))
                line = self._reader.readline(MAX_MESSAGE_BYTES + 1)
            except socket.timeout as exc:
                self.close()
                raise BridgeTimeoutError(
                    "Timed out waiting for Blender bridge response; mutation outcome is unknown"
                ) from exc
            except OSError as exc:
                self.close()
                raise BridgeConnectionError("Blender bridge connection failed: {0}".format(exc)) from exc

            if not line:
                self.close()
                raise BridgeConnectionError("Connection closed by Blender bridge")
            if len(line) > MAX_MESSAGE_BYTES or not line.endswith(b"\n"):
                self.close()
                raise BridgeProtocolError("Bridge response is oversized or not newline framed")
            try:
                response = validate_response(json.loads(line.decode("utf-8")), request_id)
            except (UnicodeDecodeError, json.JSONDecodeError) as exc:
                self.close()
                raise BridgeProtocolError("Bridge returned invalid JSON") from exc
            except BridgeProtocolError:
                self.close()
                raise

            status = response["status"]
            if status == STATUS_SUCCESS:
                return response.get("result")
            error = response["error"]
            if status == STATUS_CANCELLED:
                raise BridgeCancelledError(error["message"], error.get("code", "CANCELLED"))
            raise BridgeRemoteError(error["message"], error.get("code", "REMOTE_ERROR"))

    def __enter__(self) -> "BridgeClient":
        self.connect()
        return self

    def __exit__(self, *_args: Any) -> None:
        self.close()
