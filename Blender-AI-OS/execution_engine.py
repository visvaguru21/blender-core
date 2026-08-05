"""
Core Execution Engine
Reads the JSON Specification and orchestrates deterministic function calls.
Supports both Blender-based products and OpenSCAD parametric templates.
"""
import json
import os
import sys

# Ensure project root is importable
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))


def load_specification(json_path: str) -> dict:
    """Loads the AI-generated JSON specification."""
    with open(json_path, 'r') as f:
        return json.load(f)


def execute_specification(spec: dict):
    """
    Maps the loaded JSON specification to deterministic function calls.
    Routes to the appropriate engine based on product type.
    """
    product = spec.get("product", "")
    engine = spec.get("engine", "blender")  # "blender" or "openscad"

    print(f"Executing build plan for: {product} (engine: {engine})")

    if engine == "openscad" or product in ("parametric_box", "custom_nameplate",
                                            "phone_stand", "cable_organizer",
                                            "openscad_template"):
        _execute_openscad(spec)
    else:
        _execute_blender(spec)


def _execute_openscad(spec: dict):
    """
    Execute an OpenSCAD-based build specification.

    Expected spec format:
    {
        "product": "parametric_box",
        "engine": "openscad",
        "template": "parametric_box",       # template name or .scad file path
        "template_code": "...",             # optional: raw .scad code
        "parameters": {"Box_Width": 100},   # parameter overrides
        "prompt": "Make it 100mm wide...",  # optional: natural language prompt
        "slice": true,                      # whether to also slice
        "output_dir": "/tmp/output"         # optional output directory
    }
    """
    from openscad_workflow import OpenSCADWorkflow

    output_dir = spec.get("output_dir")
    wf = OpenSCADWorkflow(output_dir=output_dir)

    # Load template
    template_code = spec.get("template_code")
    template_name = spec.get("template", "custom_template")
    template_path = spec.get("template_path")

    if template_code:
        result = wf.load_from_code(template_code, name=template_name)
    elif template_path and os.path.isfile(template_path):
        result = wf.load_from_file(template_path)
    else:
        # Try to find in template library
        from blender_core.openscad.template_manager import get_template
        tmpl = get_template(template_name)
        if tmpl:
            result = wf.load_from_file(tmpl["path"])
        else:
            print(f"Error: Template '{template_name}' not found.")
            return

    if result.get("status") != "success":
        print(f"Error loading template: {result.get('message', 'Unknown error')}")
        return

    print(f"Loaded template with {result['schema']['total_parameters']} parameters")

    # Apply parameters
    params = spec.get("parameters", {})
    if params:
        validation = wf.apply_parameters(params)
        print(validation.get("summary", ""))

        if validation.get("warnings"):
            for w in validation["warnings"]:
                print(f"  ⚠️  {w}")

    # Render
    print("Rendering STL...")
    render_result = wf.render(timeout=spec.get("render_timeout", 120))

    if render_result.get("status") == "success":
        print(f"  ✅ Rendered: {render_result['output_path']}")
        print(f"     Size: {render_result['file_size_mb']} MB")
        print(f"     Time: {render_result['render_time_s']}s")
    else:
        print(f"  ❌ Render failed: {render_result.get('errors', [])}")
        return

    # Slice (optional)
    if spec.get("slice", False):
        print("Slicing for Bambu Lab P1S...")
        slice_result = wf.slice(spec.get("slicer_settings"))
        if slice_result and slice_result.get("status") == "success":
            metrics = slice_result.get("metrics", {})
            print(f"  ✅ Print time: {metrics.get('print_time_str', 'N/A')}")
            print(f"     Filament: {metrics.get('filament_used_m', 'N/A')}m")
        else:
            print(f"  ⚠️  Slicing issue: {slice_result}")


def _execute_blender(spec: dict):
    """
    Execute a Blender-based build specification.
    (Placeholder — existing logic for MCP Blender products.)
    """
    product = spec.get("product")
    print(f"Blender product: {product}")
    # Example mapper logic goes here
    # e.g., if product == 'Nameplate':
    #   create_text(...)
    #   boolean(...)


if __name__ == "__main__":
    # Example Usage
    if len(sys.argv) > 1:
        json_spec_path = sys.argv[1]
    else:
        json_spec_path = "schemas/nameplate.json"

    if os.path.exists(json_spec_path):
        spec = load_specification(json_spec_path)
        execute_specification(spec)
    else:
        print(f"Spec file not found: {json_spec_path}")
        print("\nExample OpenSCAD spec:")
        example = {
            "product": "parametric_box",
            "engine": "openscad",
            "template": "parametric_box",
            "parameters": {
                "Box_Width": 100,
                "Label_Text": "VISVA",
                "Enable_Lid": False
            },
            "slice": True
        }
        print(json.dumps(example, indent=2))

