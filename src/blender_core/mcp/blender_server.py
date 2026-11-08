import json
from pathlib import Path

try:
    from mcp.server.mcpserver import MCPServer as FastMCP
except ImportError:
    from mcp.server.fastmcp import FastMCP

from .bridge_protocol import BridgeClient

mcp = FastMCP("blender-core-copilot")

bridge = BridgeClient()

@mcp.tool()
def blender_call(name: str, args: str = "{}", active_object: str = "", mode: str = "") -> str:
    """Run a Blender operator with resilient context resolution.
    
    Args:
        name: Operator name without bpy.ops (e.g. mesh.primitive_cube_add, object.modifier_apply)
        args: JSON string of keyword arguments
        active_object: Optional name of object to set active before running the operator
        mode: Optional interaction mode to ensure ('OBJECT', 'EDIT', etc.)
    """
    try:
        parsed_args = json.loads(args) if args.strip() else {}
    except json.JSONDecodeError as e:
        return json.dumps({"error": f"Invalid args JSON: {e}"})
        
    try:
        payload = {"name": name, "args": parsed_args}
        if active_object:
            payload["active_object"] = active_object
        if mode:
            payload["mode"] = mode
        result = bridge.call("blender_call", payload)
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
def blender_verify_mesh(object_name: str, assertions: str = "{}") -> str:
    """Verify mesh geometry metrology and evaluate spatial assertions.

    Returns exact bounding box dimensions (mm), watertightness, volume,
    manifoldness, overhangs, and assertion pass/fail results with exact deltas.

    Args:
        object_name: Name of the Blender object to verify (e.g. 'Cube').
        assertions: Optional JSON string of assertion rules, e.g.:
            {"expected_dimensions_mm": [60, 40, 10], "tolerance_mm": 0.1,
             "must_be_watertight": true, "rests_on_z_zero": true,
             "max_non_manifold_edges": 0, "min_volume_mm3": 1000}
    """
    try:
        parsed_assertions = json.loads(assertions) if assertions.strip() else {}
    except json.JSONDecodeError as exc:
        return json.dumps({"success": False, "error": f"Invalid assertions JSON: {exc}"})

    try:
        result = bridge.call("verify_mesh", {
            "object_name": object_name,
            "assertions": parsed_assertions
        })
        return json.dumps(result)
    except Exception as exc:
        return json.dumps({"success": False, "error": str(exc)})

@mcp.tool()
def blender_render_inspect(object_name: str = "", resolution: int = 512, wireframe: bool = True) -> str:
    """Render a 4-view orthographic contact sheet (Front, Right, Top, Isometric) in Workbench.
    
    Returns base64 PNG and file path so multimodal AI models can visually inspect the geometry.
    
    Args:
        object_name: Name of target object to frame, or empty string for all visible meshes.
        resolution: Resolution of composite image (default 512x512).
        wireframe: Whether to overlay wireframe lines on shaded surfaces.
    """
    try:
        result = bridge.call("render_inspect", {
            "object_name": object_name if object_name.strip() else None,
            "resolution": resolution,
            "wireframe": wireframe
        })
        return json.dumps(result)
    except Exception as exc:
        return json.dumps({"success": False, "error": str(exc)})

@mcp.tool()
def blender_cad_primitive(
    shape: str,
    name: str,
    dimensions_mm: str = "[10, 10, 10]",
    location_mm: str = "[0, 0, 0]",
    rotation_deg: str = "[0, 0, 0]",
    align_z0: bool = True,
) -> str:
    """Create a parametric CAD solid (box, cylinder, sphere, cone, torus) in millimetres.
    
    Args:
        shape: Primitive type: 'box', 'cylinder', 'sphere', 'cone', 'torus'.
        name: Name for the created object.
        dimensions_mm: JSON list of dimensions in mm (e.g. '[60, 40, 10]' for box).
        location_mm: JSON list [x, y, z] target location in mm.
        rotation_deg: JSON list [rx, ry, rz] Euler rotation in degrees.
        align_z0: If True, rests the bottom of the object flush on Z=location[2] (build plate).
    """
    try:
        dims = json.loads(dimensions_mm) if dimensions_mm.strip() else [10, 10, 10]
        loc = json.loads(location_mm) if location_mm.strip() else [0, 0, 0]
        rot = json.loads(rotation_deg) if rotation_deg.strip() else [0, 0, 0]
        result = bridge.call("cad_primitive", {
            "shape": shape,
            "name": name,
            "dimensions_mm": dims,
            "location_mm": loc,
            "rotation_deg": rot,
            "align_z0": align_z0,
        })
        return json.dumps(result)
    except Exception as exc:
        return json.dumps({"success": False, "error": str(exc)})

@mcp.tool()
def blender_cad_boolean(
    target_name: str,
    tool_name: str,
    operation: str = "DIFFERENCE",
    solver: str = "EXACT",
    delete_tool: bool = True,
) -> str:
    """Apply a boolean operation (DIFFERENCE, UNION, INTERSECT) between two objects.
    
    Automatically handles transform applications and mesh normal cleanup.
    
    Args:
        target_name: Name of target object receiving the boolean.
        tool_name: Name of cutter / tool object.
        operation: 'DIFFERENCE', 'UNION', or 'INTERSECT'.
        solver: 'EXACT' (recommended) or 'FAST'.
        delete_tool: Whether to delete the tool object after applying (default True).
    """
    try:
        result = bridge.call("cad_boolean", {
            "target_name": target_name,
            "tool_name": tool_name,
            "operation": operation,
            "solver": solver,
            "delete_tool": delete_tool,
        })
        return json.dumps(result)
    except Exception as exc:
        return json.dumps({"success": False, "error": str(exc)})

@mcp.tool()
def blender_cad_hole(
    target_name: str,
    location_mm: str = "[0, 0, 0]",
    axis: str = "Z",
    diameter_mm: float = 5.0,
    depth_mm: float = 20.0,
    counterbore_diameter_mm: float = 0.0,
    counterbore_depth_mm: float = 0.0,
) -> str:
    """Cut a through-hole or counterbored screw hole into a target object.
    
    Args:
        target_name: Object to cut hole into.
        location_mm: JSON list [x, y, z] center of the hole entry in mm.
        axis: Orientation axis ('X', 'Y', or 'Z').
        diameter_mm: Hole bore diameter in mm.
        depth_mm: Hole depth in mm.
        counterbore_diameter_mm: Optional wider diameter for screw head recess.
        counterbore_depth_mm: Optional depth for counterbore recess.
    """
    try:
        loc = json.loads(location_mm) if location_mm.strip() else [0, 0, 0]
        payload = {
            "target_name": target_name,
            "location_mm": loc,
            "axis": axis,
            "diameter_mm": diameter_mm,
            "depth_mm": depth_mm,
        }
        if counterbore_diameter_mm > 0 and counterbore_depth_mm > 0:
            payload["counterbore_diameter_mm"] = counterbore_diameter_mm
            payload["counterbore_depth_mm"] = counterbore_depth_mm
        result = bridge.call("cad_hole", payload)
        return json.dumps(result)
    except Exception as exc:
        return json.dumps({"success": False, "error": str(exc)})

@mcp.tool()
def blender_cad_fillet_chamfer(
    target_name: str,
    edge_filter: str = "VERTICAL",
    radius_mm: float = 2.0,
    mode: str = "FILLET",
    segments: int = 4,
) -> str:
    """Apply a fillet or chamfer to edges selected by semantic geometric properties.
    
    Avoids brittle edge index guessing by selecting edges geometrically.
    
    Args:
        target_name: Name of object to bevel.
        edge_filter: 'VERTICAL' (corner edges), 'HORIZONTAL' (flat edges), 'Z_MAX' (top edges), 'Z_MIN' (bottom edges), 'ALL'.
        radius_mm: Fillet radius or chamfer offset in mm.
        mode: 'FILLET' (curved) or 'CHAMFER' (angled flat).
        segments: Number of bevel segments for fillets (default 4).
    """
    try:
        result = bridge.call("cad_fillet_chamfer", {
            "target_name": target_name,
            "edge_filter": edge_filter,
            "radius_mm": radius_mm,
            "mode": mode,
            "segments": segments,
        })
        return json.dumps(result)
    except Exception as exc:
        return json.dumps({"success": False, "error": str(exc)})

@mcp.tool()
def blender_cad_align(
    source_name: str,
    target_name: str,
    mode: str = "CENTER_XY",
) -> str:
    """Snap or align source object relative to target object in 3D space.
    
    Args:
        source_name: Object to move.
        target_name: Reference anchor object.
        mode: 'CENTER_XY' (center in XY), 'STACK_ON_TOP' (place source on top of target), 'FLUSH_BOTTOM' (align bottoms).
    """
    try:
        result = bridge.call("cad_align", {
            "source_name": source_name,
            "target_name": target_name,
            "mode": mode,
        })
        return json.dumps(result)
    except Exception as exc:
        return json.dumps({"success": False, "error": str(exc)})

@mcp.tool()
def blender_import_stl(
    filepath: str,
    object_name: str = "",
) -> str:
    """Import an STL mesh artifact into the active Blender scene.
    
    Supports task-owned STL paths (e.g. 'artifacts/build123d/<id>/model.stl')
    or absolute file paths.
    
    Args:
        filepath: Relative or absolute path to the STL file.
        object_name: Optional name to assign to the imported Blender object.
    """
    try:
        result = bridge.call("import_stl", {
            "filepath": filepath,
            "object_name": object_name,
        })
        return json.dumps(result)
    except Exception as exc:
        return json.dumps({"success": False, "error": str(exc)})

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
    """Generate build123d CAD artifacts, parametric recipes, and save revision-bound spatial comments.

    Actions are 'build', 'recipe', 'snapshot', and 'comment'.
    'build' accepts a bounded technique (box, cylinder, or sphere) with dimensions_mm.
    'recipe' compiles a multi-step CAD recipe of primitives (box, cylinder, sphere),
    boolean cuts/fuses, fillets, chamfers, and rotations into a watertight solid.
    'comment' accepts a surface selection in BUILD123D_WORLD_MM_Z_UP and never mutates geometry.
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
