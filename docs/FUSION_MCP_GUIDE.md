# Fusion 360 MCP Integration Guide for `blender-core`

> **Out of scope:** This Fusion integration is retained for reference only. It is
> not part of the supported product workflow. See [Supported Scope](SCOPE.md).

This guide explains how to use Fusion 360 MCP integration directly within `blender-core`.

---

## 1. Overview & Location of Components

1. **MCP Schemas**:
   - Registered in Antigravity IDE: `/Users/visva/.gemini/antigravity-ide/mcp/fusion-cad/`
   - Configured tools: `create_rectangle`, `sketch_circle`, `sketch_line`, `sketch_polyline`, `extrude_profile`, `extrude_cut`, `fillet_edges`, `chamfer_edges`, `clear_all`.

2. **Fusion MCP Server**:
   - Codebase location: `/Users/visva/gemini-projects/Fusion-Mcp-Server/`
   - Stdio MCP Server: `/Users/visva/gemini-projects/Fusion-Mcp-Server/server.py`
   - Fusion 360 HTTP Add-in Script: `/Users/visva/gemini-projects/Fusion-Mcp-Server/Scripts/fusion_http_server/`

3. **Python Client Module in `blender-core`**:
   - [fusion_mcp_client.py](file:///Users/visva/blender-core/fusion_mcp_client.py)

---

## 2. Prerequisites & Running Fusion 360 HTTP Server

To perform live CAD modeling in Autodesk Fusion 360:

1. Open **Autodesk Fusion 360**.
2. Press **Shift + S** (or go to **Utilities** -> **Scripts and Add-Ins**).
3. Under **My Scripts**, ensure `fusion_http_server` is present (if missing, click `+` and choose `/Users/visva/gemini-projects/Fusion-Mcp-Server/Scripts/fusion_http_server`).
4. Select `fusion_http_server` and click **Run**.
5. The message `Fusion HTTP Server started on port 8080!` will confirm it is active.

---

## 3. Using `fusion_mcp_client.py` in Python / Blender Scripts

You can import and use `FusionMCPClient` directly in any Python script within `blender-core` or Blender Python console:

```python
from fusion_mcp_client import FusionMCPClient

client = FusionMCPClient()

# Check connection status
if client.is_connected():
    print("Connected to Fusion 360!")

# Clear existing design
client.clear_all()

# Create a 10cm x 5cm box with 3cm extrusion
client.create_rectangle(length=10.0, width=5.0, x=0, z=0)
client.extrude_profile(distance=3.0)

# Round all edges by 0.5cm
client.fillet_edges(radius=0.5)
```

---

## 4. MCP Server Tools Reference

| MCP Tool | Functionality | Key Parameters |
|---|---|---|
| `create_rectangle` | Draw rectangle on XZ plane | `length`, `width`, `x`, `z` (cm) |
| `sketch_circle` | Draw circle on XZ plane | `radius` or `diameter`, `x`, `z` (cm) |
| `sketch_line` | Draw line segment on XZ plane | `xOne`, `zOne`, `xTwo`, `zTwo` (cm) |
| `sketch_polyline` | Draw connected line segments | `points`: list of `{"x": float, "z": float}` |
| `extrude_profile` | Extrude sketch along Y axis | `distance` (cm, positive = up, negative = down) |
| `extrude_cut` | Cut through bodies along Y axis | `distance` (cm) |
| `fillet_edges` | Round all edges of last body | `radius` (cm) |
| `chamfer_edges` | Bevel all edges of last body | `distance` (cm), `angle` (deg) |
| `clear_all` | Clear current workspace | None |
