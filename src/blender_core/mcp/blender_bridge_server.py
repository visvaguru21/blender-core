import bpy
import json
import socket
import threading
import queue
import traceback
import sys

PORT = 9877
HOST = "127.0.0.1"

class BridgeServer:
    def __init__(self, port=PORT):
        self.port = port
        self.host = HOST
        self.job_queue = queue.Queue()
        self.results = {}
        self.server_socket = None
        self.running = True

    def start(self):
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
                file_in = conn.makefile("r", encoding="utf-8")
                for line in file_in:
                    line = line.strip()
                    if not line:
                        continue
                    try:
                        req = json.loads(line)
                        job_id = req.get("id")
                        method = req.get("method")
                        args = req.get("params", {})
                        
                        # Wait event
                        event = threading.Event()
                        
                        self.job_queue.put({
                            "id": job_id,
                            "method": method,
                            "params": args,
                            "event": event
                        })
                        
                        event.wait()
                        
                        res = self.results.pop(job_id, {"error": "No result"})
                        conn.sendall((json.dumps(res) + "\n").encode("utf-8"))
                        
                    except json.JSONDecodeError:
                        conn.sendall(b'{"error": "Invalid JSON"}\n')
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
                    self.results[job_id] = {"id": job_id, "result": result}
                except Exception as e:
                    traceback.print_exc()
                    self.results[job_id] = {"id": job_id, "error": str(e)}
                finally:
                    job["event"].set()
            except queue.Empty:
                break
        
        return 0.05  # run every 50ms
        
    def _execute_method(self, method, params):
        if method == "ping":
            return "pong"
        elif method == "run_python":
            code = params.get("code", "")
            # Clean room implementation of run_python
            local_vars = {"bpy": bpy}
            try:
                # Capture stdout? Just return eval if simple, else exec
                try:
                    res = eval(code, {"__builtins__": __builtins__}, local_vars)
                    return {"output": str(res)}
                except SyntaxError:
                    exec(code, {"__builtins__": __builtins__}, local_vars)
                    return {"status": "success"}
            except Exception as e:
                return {"error": str(e), "traceback": traceback.format_exc()}
        elif method == "blender_call":
            # Wave 1 & 2: Operator calling with context override.
            name = params.get("name")
            args = params.get("args", {})
            
            try:
                op = eval(f"bpy.ops.{name}")
            except Exception as e:
                return {"error": f"Operator not found: {e}"}
                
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
            
            try:
                res = None
                if required_area:
                    # Find area and override context
                    override_success = False
                    for window in bpy.context.window_manager.windows:
                        for area in window.screen.areas:
                            if area.type == required_area:
                                for region in area.regions:
                                    if region.type == 'WINDOW':
                                        with bpy.context.temp_override(window=window, area=area, region=region):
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
                    
                return {"status": "success", "result": list(res) if res else ["FINISHED"]}
            except Exception as e:
                return {"error": str(e), "traceback": traceback.format_exc()}
        elif method == "get_scene":
            objects = [{"name": obj.name, "type": obj.type} for obj in bpy.data.objects]
            return {"objects": objects}
        else:
            raise ValueError(f"Unknown method {method}")

    def stop(self):
        self.running = False
        if self.server_socket:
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
