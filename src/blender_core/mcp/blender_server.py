import json
from pathlib import Path
from mcp.server.fastmcp import FastMCP

from .bridge_protocol import BridgeClient

mcp = FastMCP("blender-core-copilot")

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

@mcp.tool()
def blender_modeling(action: str, request: str = "{}") -> str:
    """Revision-bound snapshot, spatial comment, plan, apply, review, export and build workflow.

    Call snapshot first. Surface selections use object_id, triangle_index,
    barycentric coordinates, radius_mm and BLENDER_WORLD_MM_Z_UP. Snapshot
    annotations with kind=spatial_comment are user-grounded edit requests; keep
    their target and protected region when proposing an operation. Apply requires
    the reviewed plan_id and explicit confirmation. No arbitrary generated code.
    """
    try:
        client = BridgeClient(request_timeout=120 if action == "build" else 30)
        try:
            result = client.call("modeling", {"action": action, "request": json.loads(request)})
            return json.dumps({"success": True, "result": result})
        finally:
            client.close()
    except Exception as exc:
        return json.dumps({"success": False, "error": str(exc)})


@mcp.tool()
def build123d_modeling(action: str, request: str = "{}") -> str:
    """Generate build123d CAD artifacts and save revision-bound spatial comments.

    Actions are build, snapshot, and comment. build accepts a bounded
    technique (box, cylinder, or sphere) with dimensions_mm. comment accepts a
    surface selection in BUILD123D_WORLD_MM_Z_UP and never mutates geometry.
    """
    try:
        from blender_core.build123d_backend import Build123dBackend

        repo_root = Path(__file__).resolve().parents[3]
        result = Build123dBackend(repo_root / "artifacts").dispatch(
            action, json.loads(request)
        )
        return json.dumps({"success": True, "result": result})
    except Exception as exc:
        return json.dumps({"success": False, "error": str(exc)})


def main() -> None:
    mcp.run()


if __name__ == "__main__":
    main()
