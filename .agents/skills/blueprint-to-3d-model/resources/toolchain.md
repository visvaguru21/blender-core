# Toolchain Specification & Tool Inventory

This document defines the tool inventory, capability probes, export routing matrix, and safe execution rules for the `blueprint-to-3d-model` skill.

## 1. MCP Tool Inventory (`blender:*`)

Server Key: `blender` (`djeada/blender-mcp-server` v0.1.3). Always qualify tool calls as `blender:<tool>`.

### Scene Inspection (4)
- `blender:blender_scene_get_info` — Returns scene unit setting, object count, active camera, render engine.
- `blender:blender_scene_list_objects` — Lists names, types, visibility, and parent relationships of scene objects.
- `blender:blender_object_get_transform` — Returns location, rotation (euler/quaternion), and scale vectors.
- `blender:blender_object_get_hierarchy` — Returns complete parent-child object graph.

### Object Manipulation (6)
- `blender:blender_object_create` — Creates basic primitives (`cube`, `sphere`, `cylinder`, `plane`, `cone`, `torus`).
- `blender:blender_object_delete` — Deletes specified object by name.
- `blender:blender_object_translate` — Sets or offsets location vector.
- `blender:blender_object_rotate` — Sets or offsets rotation vector.
- `blender:blender_object_scale` — Sets scale vector.
- `blender:blender_object_duplicate` — Duplicates specified object.

### Materials (5)
- `blender:blender_material_list` — Lists all materials in file/scene.
- `blender:blender_material_create` — Creates a new material.
- `blender:blender_material_assign` — Assigns material to object.
- `blender:blender_material_set_color` — Sets base color / RGB values.
- `blender:blender_material_set_texture` — Binds image texture path.

### Rendering & Export (5)
- `blender:blender_render_still` — Renders current view/camera to image file.
- `blender:blender_render_animation` — Renders frame range.
- `blender:blender_export_gltf` — Exports scene/selection to glTF/GLB.
- `blender:blender_export_obj` — Exports scene/selection to Wavefront OBJ.
- `blender:blender_export_fbx` — Exports scene/selection to FBX.

### History (2)
- `blender:blender_history_undo` — Undoes last operation (push-undo active on standard tools).
- `blender:blender_history_redo` — Redoes last undone operation.

### Python Execution (5)
- `blender:blender_python_exec` — Executes Python script or inline snippet (`script_path`, `args`, `timeout_seconds`, `transport="bridge"|"headless"`).
- `blender:blender_python_exec_async` — Spawns async background Python execution job.
- `blender:blender_job_status` — Queries status of async Python job.
- `blender:blender_job_cancel` — Cancels running async job.
- `blender:blender_job_list` — Lists all tracked background jobs.

> **Critical Notice:** There are **NO native STL, 3MF, or STEP export tools** in Blender MCP server v0.1.3, and **NO generative AI 3D tools**. Export routing must follow the rules below.

---

## 2. Export Routing Matrix

| Format | Authoring Engine / Producer | Method / Tool | Notes |
|---|---|---|---|
| **STEP** | `build123d` | `build123d.export_step()` | **Mandatory** for CAD. Blender cannot export STEP (no BREP kernel). |
| **3MF** | `build123d` | `build123d.Mesher()` | Carries print metadata; automatically flags non-manifold meshes. |
| **STL** | `build123d` / Blender Python script | `build123d.export_stl()` or `bpy.ops.wm.stl_export()` via Python exec | Preferred via `build123d`. Blender fallback requires committed script. |
| **glTF / GLB** | `build123d` / Blender MCP | `blender:blender_export_gltf` or `build123d.export_gltf()` | Visualization and web assets. |
| **OBJ / FBX** | Blender MCP | `blender:blender_export_obj` / `blender:blender_export_fbx` | Organic/mesh interchange formats. |
| **2D Drawing (SVG/DXF)** | `build123d` | `build123d.ExportSVG` / `ExportDXF` | Auto-generated from BREP projection (`project_to_viewport()`). |
| **PNG Render** | Blender MCP | `blender:blender_render_still` | Multi-view validation and visual checks. |

---

## 3. Capability Probe Procedure

Run `scripts/doctor.py` during Step 0 Preflight to probe runtime capabilities:

```bash
python scripts/doctor.py
```

`doctor.py` checks:
1. Python dependencies (`build123d`, `trimesh`, `numpy`, `jsonschema`, `Pillow`, `gradio_client`).
2. Blender executable path and version (`blender --version`).
3. Availability of `blender:*` MCP tools by querying server status or inspecting schema environment.

---

## 4. Safe Execution & Approved Script Roots

1. **Approved Script Roots:** All Python scripts passed to `blender:blender_python_exec(script_path=...)` must reside inside the project workspace directory (e.g. `<workspace>/.agents/skills/blueprint-to-3d-model/blender_scripts/`).
2. **Safe Mode Limitations:** File reads and writes are restricted to project directory paths. Absolute paths outside workspace roots are prohibited.
3. **Module Blocklist inside Blender:** `subprocess`, `shutil`, `socket`, `webbrowser`, `ctypes`, `multiprocessing` are blocked inside Blender's Python runtime.
   - **Rule:** Scripts performing system commands or external validator invocations must run in external Python (`scripts/`), NOT inside Blender (`blender_scripts/`).
4. **Checkpoint Policy:** `blender:blender_python_exec` bypasses Blender's automatic undo buffer. Execute `blender_scripts/checkpoint.py` before any mutating Blender operation.
