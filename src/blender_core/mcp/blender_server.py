import json
import socket
import base64
from typing import Optional
from mcp.server.fastmcp import FastMCP

mcp = FastMCP("blender-core-copilot")

# Bridge client to connect to the Blender TCP server
class BridgeClient:
    def __init__(self, host="127.0.0.1", port=9876):
        self.host = host
        self.port = port
        self.conn = None
        self.req_id = 0
        
    def connect(self):
        if self.conn:
            return
        self.conn = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        self.conn.connect((self.host, self.port))
        
    def call(self, method: str, params: dict = None) -> dict:
        self.connect()
        self.req_id += 1
        req = {
            "id": self.req_id,
            "method": method,
            "params": params or {}
        }
        self.conn.sendall((json.dumps(req) + "\\n").encode("utf-8"))
        
        # Read response
        f = self.conn.makefile("r", encoding="utf-8")
        line = f.readline()
        if not line:
            raise Exception("Connection closed by bridge")
        res = json.loads(line)
        if "error" in res:
            raise Exception(res["error"])
        return res.get("result")

bridge = BridgeClient()

@mcp.tool()
def blender_call(name: str, args: str = "{}") -> str:
    """Run a Blender operator.
    
    Args:
        name: Operator name without bpy.ops (e.g. mesh.primitive_cube_add)
        args: JSON string of arguments
    """
    try:
        parsed_args = json.loads(args) if args.strip() else {}
    except json.JSONDecodeError as e:
        return json.dumps({"error": f"Invalid args JSON: {e}"})
        
    try:
        result = bridge.call("blender_call", {"name": name, "args": parsed_args})
        return json.dumps({"success": True, "result": result})
    except Exception as e:
        return json.dumps({"success": False, "error": str(e)})

@mcp.tool()
def blender_python(code: str) -> str:
    """Execute arbitrary Python code inside Blender.
    
    Args:
        code: Python code to run. `bpy` is automatically available.
    """
    try:
        result = bridge.call("run_python", {"code": code})
        return json.dumps({"success": True, "result": result})
    except Exception as e:
        return json.dumps({"success": False, "error": str(e)})

@mcp.tool()
def blender_scene() -> str:
    """Get a summary of the current Blender scene (objects and types)."""
    try:
        result = bridge.call("get_scene")
        return json.dumps({"success": True, "scene": result})
    except Exception as e:
        return json.dumps({"success": False, "error": str(e)})

if __name__ == "__main__":
    mcp.run()
