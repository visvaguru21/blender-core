"""
OpenSCAD End-to-End Workflow Orchestrator
Ties together: parser → AI bridge → renderer → Blender import → Bambu slicer
into a single pipeline that can be driven by prompt.
"""

import os
import json
import time
from typing import Dict, Any, Optional, List

from blender_core.openscad.openscad_parser import parse_scad, format_parameters_table
from blender_core.openscad.openscad_renderer import (
    render_stl, render_preview, render_batch,
    save_scad_from_code, check_openscad_installed, get_openscad_version,
    DEFAULT_OUTPUT_DIR, RenderConfig
)
from blender_core.openscad.openscad_ai_bridge import (
    build_customization_prompt, validate_parameters,
    merge_with_defaults, parse_ai_response, generate_summary,
)


class OpenSCADWorkflow:
    """
    End-to-end orchestrator for OpenSCAD parametric model workflows.
    
    Supports:
    - Loading .scad from file path or raw code string
    - Parsing parameters
    - AI-driven customization via prompt
    - Headless STL rendering
    - Integration with Blender MCP and Bambu slicer
    """

    def __init__(self, output_dir: Optional[str] = None):
        self.output_dir = output_dir or DEFAULT_OUTPUT_DIR
        self.scad_path: Optional[str] = None
        self.schema: Optional[Dict[str, Any]] = None
        self.overrides: Optional[Dict[str, Any]] = None
        self.render_result: Optional[Dict[str, Any]] = None
        self.slice_result: Optional[Dict[str, Any]] = None
        os.makedirs(self.output_dir, exist_ok=True)

    def check_environment(self) -> Dict[str, Any]:
        """Check that all required tools are available."""
        status = {
            "openscad_installed": check_openscad_installed(),
            "openscad_version": get_openscad_version(),
            "output_dir": self.output_dir,
            "output_dir_writable": os.access(self.output_dir, os.W_OK),
        }

        # Check Bambu slicer
        bambu_cli = "/Applications/BambuStudio.app/Contents/MacOS/BambuStudio"
        status["bambu_slicer_installed"] = os.path.isfile(bambu_cli)

        return status

    # --- Step 1: Load .scad source ---

    def load_from_file(self, scad_path: str) -> Dict[str, Any]:
        """Load a .scad file from disk and parse its parameters."""
        if not os.path.isfile(scad_path):
            return {"status": "error", "message": f"File not found: {scad_path}"}

        self.scad_path = scad_path
        self.schema = parse_scad(scad_path, is_file=True)
        return {
            "status": "success",
            "scad_path": scad_path,
            "schema": self.schema,
            "parameters_table": format_parameters_table(self.schema),
        }

    def load_from_code(self, code: str, name: str = "custom_template") -> Dict[str, Any]:
        """
        Accept raw .scad code (e.g. pasted from MakerWorld), save it,
        and parse its parameters.
        """
        self.scad_path = save_scad_from_code(code, self.output_dir, name)
        self.schema = parse_scad(code)
        return {
            "status": "success",
            "scad_path": self.scad_path,
            "schema": self.schema,
            "parameters_table": format_parameters_table(self.schema),
        }

    # --- Step 2: Generate AI Prompt / Apply Parameters ---

    def get_customization_prompt(self, user_request: str, template_name: Optional[str] = None) -> str:
        """
        Generate the AI prompt that maps user's request to parameters.
        The caller (AI agent) should use this prompt to generate parameter overrides.
        """
        if not self.schema:
            raise ValueError("No schema loaded. Call load_from_file() or load_from_code() first.")

        return build_customization_prompt(
            self.schema, user_request,
            template_name=template_name or os.path.basename(self.scad_path or "template"),
        )

    def apply_parameters(self, overrides: Dict[str, Any]) -> Dict[str, Any]:
        """
        Apply and validate parameter overrides against the loaded schema.
        
        Args:
            overrides: Dict of parameter name → value (from AI or manual input).
        
        Returns:
            Validation result with valid_params, warnings, summary.
        """
        if not self.schema:
            raise ValueError("No schema loaded.")

        validation = validate_parameters(overrides, self.schema)
        self.overrides = validation["valid_params"]

        summary = generate_summary(self.schema, self.overrides, validation)
        validation["summary"] = summary

        return validation

    def apply_from_ai_response(self, ai_response_text: str) -> Dict[str, Any]:
        """
        Parse an AI agent's response text to extract parameter overrides,
        then validate and apply them.
        """
        parsed = parse_ai_response(ai_response_text)
        if parsed is None:
            return {
                "status": "error",
                "message": "Could not parse AI response as JSON. Response was: " + ai_response_text[:200],
            }

        return self.apply_parameters(parsed)

    # --- Step 3: Render to STL ---

    def render(self, timeout: int = 120) -> Dict[str, Any]:
        """Render the loaded .scad with applied parameters to STL."""
        if not self.scad_path:
            return {"status": "error", "message": "No .scad file loaded."}

        base_name = os.path.splitext(os.path.basename(self.scad_path))[0]
        output_stl = os.path.join(self.output_dir, f"{base_name}_custom.stl")

        config = RenderConfig(
            output_path=output_stl,
            params=self.overrides,
            timeout=timeout,
        )
        self.render_result = render_stl(
            scad_path=self.scad_path,
            config=config,
        )

        return self.render_result

    def render_preview_image(self) -> Dict[str, Any]:
        """Render a PNG preview of the current model."""
        if not self.scad_path:
            return {"status": "error", "message": "No .scad file loaded."}

        config = RenderConfig(params=self.overrides)
        return render_preview(
            scad_path=self.scad_path,
            config=config,
        )

    def render_variations(self, variations: List[Dict[str, Any]], timeout: int = 120) -> List[Dict[str, Any]]:
        """
        Render multiple variations of the same template.
        
        Args:
            variations: List of {'name': str, 'params': dict}
        """
        if not self.scad_path:
            return [{"status": "error", "message": "No .scad file loaded."}]

        config = RenderConfig(timeout=timeout)
        return render_batch(
            scad_path=self.scad_path,
            variations=variations,
            output_dir=self.output_dir,
            config=config,
        )

    # --- Step 4: Slice with Bambu ---

    def slice(self, settings_path: Optional[str] = None) -> Dict[str, Any]:
        """
        Slice the rendered STL using bambu_ai_slicer.
        Must be called after render().
        """
        if not self.render_result or self.render_result.get("status") != "success":
            return {"status": "error", "message": "No successful render to slice. Call render() first."}

        stl_path = self.render_result["output_path"]

        try:
            from blender_core.slicer.bambu_ai_slicer import slice_model, analyze_results
            if slice_model(stl_path, settings_path):
                self.slice_result = analyze_results()
                return self.slice_result or {"status": "error", "message": "Slicing completed but analysis failed."}
            else:
                return {"status": "error", "message": "Slicing failed."}
        except ImportError:
            return {
                "status": "error",
                "message": "bambu_ai_slicer module not found. Ensure bambu_ai_slicer.py is in the project.",
            }

    # --- Full Pipeline ---

    def run_pipeline(
        self,
        source: str,
        user_request: str,
        is_file: bool = False,
        name: str = "custom_template",
        do_slice: bool = True,
        timeout: int = 120,
    ) -> Dict[str, Any]:
        """
        Execute the full pipeline: load → parse → (prompt) → render → slice.
        
        Note: This method applies the user_request as manual parameter overrides
        parsed from JSON. For AI-driven customization, use get_customization_prompt()
        and apply_from_ai_response() instead.
        
        Args:
            source: File path (if is_file=True) or raw .scad code string.
            user_request: JSON string of parameter overrides, or natural language
                         (if called from AI agent context).
            is_file: Whether source is a file path.
            name: Template name for code-based input.
            do_slice: Whether to also run Bambu slicer after rendering.
            timeout: Render timeout in seconds.
        
        Returns:
            Combined result dict with all pipeline stages.
        """
        pipeline_result = {
            "pipeline_stages": {},
            "overall_status": "success",
        }

        # Stage 1: Load
        if is_file:
            load_result = self.load_from_file(source)
        else:
            load_result = self.load_from_code(source, name)
        pipeline_result["pipeline_stages"]["load"] = load_result
        if load_result.get("status") != "success":
            pipeline_result["overall_status"] = "error"
            return pipeline_result

        # Stage 2: Apply parameters (try parsing user_request as JSON)
        try:
            overrides = json.loads(user_request)
            if isinstance(overrides, dict):
                apply_result = self.apply_parameters(overrides)
                pipeline_result["pipeline_stages"]["customize"] = apply_result
        except (json.JSONDecodeError, TypeError):
            # Not JSON — this is a natural language request
            # The AI agent should use get_customization_prompt() instead
            pipeline_result["pipeline_stages"]["customize"] = {
                "status": "skipped",
                "message": "User request is natural language. Use AI bridge for parameter extraction.",
                "prompt": self.get_customization_prompt(user_request),
            }

        # Stage 3: Render
        render_result = self.render(timeout=timeout)
        pipeline_result["pipeline_stages"]["render"] = render_result
        if render_result.get("status") != "success":
            pipeline_result["overall_status"] = "error"
            return pipeline_result

        # Stage 4: Slice (optional)
        if do_slice:
            slice_result = self.slice()
            pipeline_result["pipeline_stages"]["slice"] = slice_result
            if not slice_result or slice_result.get("status") == "error":
                pipeline_result["overall_status"] = "partial"

        return pipeline_result


def get_pipeline_status_summary(result: Dict[str, Any]) -> str:
    """Generate a human-readable status summary of a pipeline run."""
    lines = []
    lines.append("# Pipeline Status\n")

    stages = result.get("pipeline_stages", {})
    status_emoji = {
        "success": "✅",
        "error": "❌",
        "partial": "⚠️",
        "skipped": "⏭️",
    }

    for stage_name, stage_result in stages.items():
        status = stage_result.get("status", "unknown")
        emoji = status_emoji.get(status, "❓")
        lines.append(f"{emoji} **{stage_name.capitalize()}**: {status}")

        if stage_name == "render" and status == "success":
            lines.append(f"   - Output: `{stage_result.get('output_path')}`")
            lines.append(f"   - Size: {stage_result.get('file_size_mb', 0)} MB")
            lines.append(f"   - Render time: {stage_result.get('render_time_s', 0)}s")

        if stage_name == "slice" and isinstance(stage_result, dict):
            metrics = stage_result.get("metrics", {})
            if metrics:
                lines.append(f"   - Print time: {metrics.get('print_time_str', 'N/A')}")
                lines.append(f"   - Filament: {metrics.get('filament_used_m', 'N/A')}m")

    lines.append(f"\n**Overall**: {result.get('overall_status', 'unknown')}")
    return "\n".join(lines)


# --- CLI Entry Point ---
if __name__ == "__main__":
    import sys

    print("OpenSCAD Workflow — Environment Check")
    print("=" * 40)

    wf = OpenSCADWorkflow()
    env = wf.check_environment()

    for key, value in env.items():
        status = "✅" if value else "❌"
        if isinstance(value, str):
            status = "ℹ️"
        print(f"  {status} {key}: {value}")
