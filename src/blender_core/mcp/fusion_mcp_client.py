"""
Fusion 360 MCP Client Bridge for Blender Core
Provides programmatic Python bindings to communicate with Autodesk Fusion 360's
HTTP API endpoint (default: http://localhost:8080).
"""

import json
import urllib.request
import urllib.error
from typing import Dict, Any, List, Optional

FUSION_DEFAULT_URL = "http://localhost:8080"


class FusionMCPClient:
    """Client for communicating with Fusion 360 MCP server."""

    def __init__(self, url: str = FUSION_DEFAULT_URL):
        self.url = url

    def is_connected(self, timeout: float = 2.0) -> bool:
        """Check if Fusion 360 HTTP server is accessible."""
        try:
            req = urllib.request.Request(
                self.url, headers={"Content-Type": "application/json"}
            )
            # Sending empty ping payload
            data = json.dumps({"tool": "ping", "params": {}}).encode("utf-8")
            with urllib.request.urlopen(req, data=data, timeout=timeout) as resp:
                return resp.status == 200
        except (urllib.error.URLError, ConnectionError):
            return False

    def _send_command(
        self, tool_name: str, params: Dict[str, Any], timeout: float = 10.0
    ) -> Dict[str, Any]:
        """Send a JSON payload to the Fusion 360 HTTP server."""
        payload = {"tool": tool_name, "params": params}
        data = json.dumps(payload).encode("utf-8")
        req = urllib.request.Request(
            self.url,
            data=data,
            headers={"Content-Type": "application/json"},
            method="POST",
        )

        try:
            with urllib.request.urlopen(req, timeout=timeout) as response:
                result = json.loads(response.read().decode("utf-8"))
                return result
        except urllib.error.URLError as e:
            return {
                "status": "error",
                "message": f"Cannot connect to Fusion 360 server at {self.url}. Is Fusion 360 and fusion_http_server.py running? Error: {e}",
            }
        except (json.JSONDecodeError, UnicodeDecodeError, ValueError) as e:
            return {
                "status": "error",
                "message": f"Unexpected error executing {tool_name}: {str(e)}",
            }

    def create_rectangle(
        self, length: float, width: float, x: float = 0.0, z: float = 0.0
    ) -> Dict[str, Any]:
        """Create a rectangle on the XZ plane in Fusion 360."""
        return self._send_command(
            "sketchRectangle", {"length": length, "width": width, "x": x, "z": z}
        )

    def sketch_line(
        self,
        x_one: float,
        z_one: float,
        x_two: Optional[float] = None,
        z_two: Optional[float] = None,
    ) -> Dict[str, Any]:
        """Draw a line segment on the XZ plane."""
        params = {"xOne": x_one, "zOne": z_one}
        if x_two is not None and z_two is not None:
            params["xTwo"] = x_two
            params["zTwo"] = z_two
        return self._send_command("sketchLine", params)

    def sketch_circle(
        self,
        radius: Optional[float] = None,
        diameter: Optional[float] = None,
        x: float = 0.0,
        z: float = 0.0,
    ) -> Dict[str, Any]:
        """Draw a circle on the XZ plane."""
        params = {"x": x, "z": z}
        if radius is not None:
            params["radius"] = radius
        if diameter is not None:
            params["diameter"] = diameter
        return self._send_command("sketchCircle", params)

    def sketch_polyline(self, points: List[Dict[str, float]]) -> Dict[str, Any]:
        """Draw connected line segments on the XZ plane."""
        return self._send_command("sketchPolyline", {"points": points})

    def extrude_profile(self, distance: float) -> Dict[str, Any]:
        """Extrude the active sketch along the Y axis."""
        return self._send_command("extrude", {"distance": distance})

    def extrude_cut(self, distance: float) -> Dict[str, Any]:
        """Cut through existing bodies using the active sketch profile."""
        return self._send_command("extrudeCut", {"distance": distance})

    def fillet_edges(self, radius: float) -> Dict[str, Any]:
        """Apply a fillet to all edges of the most recent body."""
        return self._send_command("fillet", {"radius": radius})

    def chamfer_edges(self, distance: float, angle: float = 45.0) -> Dict[str, Any]:
        """Apply a chamfer bevel to all edges of the most recent body."""
        return self._send_command("chamfer", {"distance": distance, "angle": angle})

    def clear_all(self) -> Dict[str, Any]:
        """Clear all sketches and bodies in Fusion 360 workspace."""
        return self._send_command("clear", {})

    def exec_code(self, code: str) -> Dict[str, Any]:
        """Execute custom Python script within Fusion 360 process."""
        return self._send_command("exec", {"code": code})

    def import_stl(self, file_path: str, unit: str = "mm") -> Dict[str, Any]:
        """Import an STL file into Fusion 360 active design."""
        code = f"""
import adsk.core, adsk.fusion
design = app.activeProduct
rootComp = design.rootComponent
unit_enum = adsk.fusion.MeshUnits.CentimeterMeshUnit if '{unit}' == 'cm' else adsk.fusion.MeshUnits.MillimeterMeshUnit

if design.designType == adsk.fusion.DesignTypes.ParametricDesignType:
    baseFeatures = rootComp.features.baseFeatures
    baseFeature = baseFeatures.add()
    baseFeature.startEdit()
    rootComp.meshBodies.add('{file_path}', unit_enum, baseFeature)
    baseFeature.finishEdit()
else:
    rootComp.meshBodies.add('{file_path}', unit_enum)
"""
        return self.exec_code(code)


if __name__ == "__main__":
    client = FusionMCPClient()
    connected = client.is_connected()
    print(
        f"Fusion 360 Connection Status (http://localhost:8080): {'CONNECTED' if connected else 'NOT CONNECTED'}"
    )
