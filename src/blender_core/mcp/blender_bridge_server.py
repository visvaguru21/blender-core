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
            from blender_core.mcp.context_guard import execute_operator_safe
            name = params.get("name")
            args = params.get("args", {})
            active_obj = params.get("active_object")
            mode = params.get("mode")
            outcome = execute_operator_safe(
                bpy, name, args, active_object_name=active_obj, mode=mode
            )
            status = outcome.get("status")
            if status == "cancelled":
                raise BridgeCancelledError(
                    outcome.get("message", "Blender operator was cancelled"),
                    "OPERATOR_CANCELLED",
                )
            if status == "error":
                raise RuntimeError(
                    outcome.get(
                        "message",
                        "Blender operator did not finish: {0}".format(outcome.get("result")),
                    )
                )
            return outcome
        elif method == "verify_mesh":
            from blender_core.diagnostics.oracle import verify_mesh_in_blender
            object_name = params.get("object_name", "")
            assertions = params.get("assertions", {})
            return verify_mesh_in_blender(object_name, assertions)
        elif method == "render_inspect":
            from blender_core.vision.inspector import render_multiview_sheet
            return render_multiview_sheet(
                object_name=params.get("object_name"),
                resolution=params.get("resolution", 512),
                wireframe=params.get("wireframe", True),
            )
        elif method == "cad_primitive":
            from blender_core.cad.csg import cad_primitive_add
            return cad_primitive_add(
                shape=params.get("shape", "box"),
                name=params.get("name", "CAD_Part"),
                dimensions_mm=params.get("dimensions_mm", [10, 10, 10]),
                location_mm=params.get("location_mm"),
                rotation_deg=params.get("rotation_deg"),
                align_z0=params.get("align_z0", True),
            )
        elif method == "cad_boolean":
            from blender_core.cad.csg import cad_boolean
            return cad_boolean(
                target_name=params.get("target_name"),
                tool_name=params.get("tool_name"),
                operation=params.get("operation", "DIFFERENCE"),
                solver=params.get("solver", "EXACT"),
                delete_tool=params.get("delete_tool", True),
            )
        elif method == "cad_hole":
            from blender_core.cad.csg import cad_hole
            return cad_hole(
                target_name=params.get("target_name"),
                location_mm=params.get("location_mm", [0, 0, 0]),
                axis=params.get("axis", "Z"),
                diameter_mm=params.get("diameter_mm", 5.0),
                depth_mm=params.get("depth_mm", 20.0),
                counterbore_diameter_mm=params.get("counterbore_diameter_mm"),
                counterbore_depth_mm=params.get("counterbore_depth_mm"),
            )
        elif method == "cad_fillet_chamfer":
            from blender_core.cad.csg import cad_fillet_chamfer
            return cad_fillet_chamfer(
                target_name=params.get("target_name"),
                edge_filter=params.get("edge_filter", "VERTICAL"),
                radius_mm=params.get("radius_mm", 2.0),
                mode=params.get("mode", "FILLET"),
                segments=params.get("segments", 4),
            )
        elif method == "cad_align":
            from blender_core.cad.csg import cad_align
            return cad_align(
                source_name=params.get("source_name"),
                target_name=params.get("target_name"),
                mode=params.get("mode", "CENTER_XY"),
            )
        elif method == "import_stl":
            import os
            from pathlib import Path
            filepath = params.get("filepath", "")
            object_name = params.get("object_name", "")
            path_obj = Path(filepath)
            if not path_obj.is_absolute():
                repo_root = Path(__file__).resolve().parents[3]
                path_obj = repo_root / filepath
            if not path_obj.exists():
                raise FileNotFoundError(f"STL file not found: {path_obj}")

            if hasattr(bpy.ops.wm, "stl_import"):
                bpy.ops.wm.stl_import(filepath=str(path_obj))
            elif hasattr(bpy.ops.import_mesh, "stl"):
                bpy.ops.import_mesh.stl(filepath=str(path_obj))
            else:
                raise RuntimeError("No Blender STL importer operator available")

            imported = bpy.context.active_object
            if imported and object_name:
                imported.name = object_name
            return {
                "success": True,
                "object_name": imported.name if imported else "",
                "filepath": str(path_obj),
            }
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
