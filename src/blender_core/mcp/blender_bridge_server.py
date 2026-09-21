import bpy
import json
import socket
import threading
import queue
import traceback
import re
import os
import secrets

from blender_core.mcp.bridge_protocol import (
    BRIDGE_HOST,
    BRIDGE_PORT,
    BRIDGE_TOKEN_ENV,
    BridgeCancelledError,
    BridgeProtocolError,
    DEFAULT_REQUEST_TIMEOUT_SECONDS,
    MAX_MESSAGE_BYTES,
    STATUS_CANCELLED,
    STATUS_ERROR,
    STATUS_SUCCESS,
    encode_message,
    make_response,
    validate_request,
)

PORT = BRIDGE_PORT
HOST = BRIDGE_HOST
QUEUE_LIMIT = 128
_OPERATOR_NAME = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*\.[A-Za-z_][A-Za-z0-9_]*$")

class BridgeServer:
    def __init__(
        self,
        port=PORT,
        request_timeout=DEFAULT_REQUEST_TIMEOUT_SECONDS,
        token=None,
    ):
        self.port = port
        self.host = HOST
        self.request_timeout = request_timeout
        self.token = token if token is not None else os.environ.get(BRIDGE_TOKEN_ENV)
        self.job_queue = queue.Queue(maxsize=QUEUE_LIMIT)
        self.server_socket = None
        self.running = True

    def start(self):
        if not self.token:
            raise RuntimeError(
                "Set {0} before starting the trusted-local Blender bridge".format(
                    BRIDGE_TOKEN_ENV
                )
            )
        self.server_socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        self.server_socket.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        self.server_socket.bind((self.host, self.port))
        self.server_socket.listen(5)
        
        print(f"Blender Bridge Server listening on {self.host}:{self.port}")
        
        # Start socket thread
        self.thread = threading.Thread(target=self._accept_connections, daemon=True)
        self.thread.start()
        
        # Register blender timer
        bpy.app.timers.register(self._process_queue)
        
    def _accept_connections(self):
        while self.running:
            try:
                conn, addr = self.server_socket.accept()
                threading.Thread(target=self._handle_client, args=(conn,), daemon=True).start()
            except Exception as e:
                if self.running:
                    print(f"Server accept error: {e}")
                
    def _handle_client(self, conn):
        with conn:
            try:
                file_in = conn.makefile("rb")
                while True:
                    raw_line = file_in.readline(MAX_MESSAGE_BYTES + 1)
                    if not raw_line:
                        break
                    if len(raw_line) > MAX_MESSAGE_BYTES or not raw_line.endswith(b"\n"):
                        conn.sendall(encode_message(make_response(
                            None, STATUS_ERROR,
                            error={
                                "code": "INVALID_FRAME",
                                "message": "Request is oversized or not newline framed",
                            },
                        )))
                        return
                    line = raw_line.strip()
                    if not line:
                        continue
                    try:
                        req = validate_request(json.loads(line.decode("utf-8")))
                        job_id = req["id"]
                        supplied_token = req.get("auth") or ""
                        if not secrets.compare_digest(supplied_token, self.token or ""):
                            conn.sendall(encode_message(make_response(
                                job_id, STATUS_ERROR,
                                error={
                                    "code": "AUTHENTICATION_FAILED",
                                    "message": "Bridge authentication failed",
                                },
                            )))
                            continue
                        method = req.get("method")
                        args = req.get("params", {})
                        event = threading.Event()
                        job = {
                            "id": job_id,
                            "method": method,
                            "params": args,
                            "event": event,
                            "response": None,
                        }
                        try:
                            self.job_queue.put(job, timeout=1.0)
                        except queue.Full:
                            conn.sendall(encode_message(make_response(
                                job_id, STATUS_ERROR,
                                error={"code": "QUEUE_FULL", "message": "Bridge work queue is full"},
                            )))
                            continue
                        if not event.wait(max(self.request_timeout, 120) if method == "modeling" and args.get("action") == "build" else self.request_timeout):
                            conn.sendall(encode_message(make_response(
                                job_id, STATUS_ERROR,
                                error={
                                    "code": "SERVER_TIMEOUT",
                                    "message": "Timed out waiting for Blender; mutation outcome is unknown",
                                },
                            )))
                            continue
                        response = job["response"] or make_response(
                            job_id, STATUS_ERROR,
                            error={"code": "NO_RESULT", "message": "Bridge produced no result"},
                        )
                        conn.sendall(encode_message(response))
                    except (json.JSONDecodeError, UnicodeDecodeError, BridgeProtocolError) as exc:
                        conn.sendall(encode_message(make_response(
                            None, STATUS_ERROR,
                            error={"code": "INVALID_REQUEST", "message": str(exc)},
                        )))
            except Exception as e:
                print(f"Client connection error: {e}")

    def _process_queue(self):
        if not self.running:
            return None
            
        while not self.job_queue.empty():
            try:
                job = self.job_queue.get_nowait()
                job_id = job["id"]
                method = job["method"]
                params = job["params"]
                
                try:
                    result = self._execute_method(method, params)
                    job["response"] = make_response(job_id, STATUS_SUCCESS, result=result)
                except BridgeCancelledError as e:
                    job["response"] = make_response(
                        job_id, STATUS_CANCELLED,
                        error={"code": e.code, "message": str(e)},
                    )
                except Exception as e:
                    traceback.print_exc()
                    job["response"] = make_response(
                        job_id, STATUS_ERROR,
                        error={
                            "code": "EXECUTION_ERROR",
                            "message": str(e),
                            "traceback": traceback.format_exc(),
                        },
                    )
                finally:
                    job["event"].set()
            except queue.Empty:
                break
        
        return 0.05  # run every 50ms
        
    def _execute_method(self, method, params):
        if method == "ping":
            return "pong"
        elif method == "modeling":
            from blender_core.modeling.scene import dispatch
            return dispatch(params["action"], params.get("request", {}))
        elif method == "run_python":
            code = params.get("code", "")
            namespace = {"bpy": bpy, "__builtins__": __builtins__}
            try:
                res = eval(code, namespace, namespace)
                return {"output": str(res)}
            except SyntaxError:
                exec(code, namespace, namespace)
                return {"status": "success"}
        elif method == "blender_call":
            # Wave 1 & 2: Operator calling with context override.
            name = params.get("name")
            args = params.get("args", {})
            
            if not isinstance(name, str) or not _OPERATOR_NAME.fullmatch(name):
                raise ValueError("Operator name must be '<category>.<operator>'")
            category, operator = name.split(".", 1)
            try:
                op = getattr(getattr(bpy.ops, category), operator)
            except AttributeError as exc:
                raise ValueError("Operator not found: {0}".format(name)) from exc
                
            # Basic context resolution based on operator name
            required_area = None
            if name.startswith("node."):
                required_area = "NODE_EDITOR"
            elif name.startswith("uv."):
                required_area = "IMAGE_EDITOR"
            elif name.startswith("sequencer."):
                required_area = "SEQUENCE_EDITOR"
            elif name.startswith("graph."):
                required_area = "GRAPH_EDITOR"
            
            res = None
            if required_area:
                # Find area and override context
                override_success = False
                for window in bpy.context.window_manager.windows:
                    for area in window.screen.areas:
                        if area.type == required_area:
                            for region in area.regions:
                                if region.type == "WINDOW":
                                    with bpy.context.temp_override(
                                        window=window, area=area, region=region
                                    ):
                                        res = op(**args)
                                    override_success = True
                                    break
                            if override_success:
                                break
                    if override_success:
                        break
                if not override_success:
                    # Fallback if area not found
                    res = op(**args)
            else:
                res = op(**args)

            result_values = set(res or {"FINISHED"})
            if "CANCELLED" in result_values:
                raise BridgeCancelledError("Blender operator was cancelled", "OPERATOR_CANCELLED")
            if "FINISHED" not in result_values:
                raise RuntimeError(
                    "Blender operator did not finish: {0}".format(sorted(result_values))
                )
            return {"status": "success", "result": sorted(result_values)}
        elif method == "get_scene":
            objects = [{"name": obj.name, "type": obj.type} for obj in bpy.data.objects]
            return {"objects": objects}
        else:
            raise ValueError(f"Unknown method {method}")

    def stop(self):
        self.running = False
        if self.server_socket:
            try:
                self.server_socket.shutdown(socket.SHUT_RDWR)
            except OSError:
                pass
            self.server_socket.close()
            
server = None

def register():
    global server
    if server is None:
        server = BridgeServer()
        server.start()

def unregister():
    global server
    if server is not None:
        server.stop()
        server = None

if __name__ == "__main__":
    register()
    
    # If running in background mode, keep Blender alive and manually process the queue
    if bpy.app.background:
        import time
        print("Running in background mode. Press Ctrl+C to stop.")
        try:
            while True:
                if server:
                    server._process_queue()
                time.sleep(0.05)
        except KeyboardInterrupt:
            pass
        finally:
            unregister()
