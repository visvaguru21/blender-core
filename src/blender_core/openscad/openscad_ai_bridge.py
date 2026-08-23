"""
OpenSCAD AI Bridge
Translates natural language prompts into OpenSCAD parameter values
using the extracted parameter schema as context.
"""

import argparse
import json
import re
from typing import Dict, Any, Optional, List
from blender_core.openscad.openscad_parser import parse_scad


def _build_prompt_header(template_name: Optional[str]) -> List[str]:
    parts = ["# OpenSCAD Parametric Model Customization\n"]
    if template_name:
        parts.append(f"**Template**: {template_name}\n")
    return parts


def _format_parameter_line(p: Dict[str, Any]) -> str:
    line = f"- **`{p['name']}`** ({p.get('type', 'unknown')})"
    line += f" — Default: `{p.get('default', 'N/A')}`"

    if p.get("description"):
        line += f" — {p['description']}"

    if p.get("range"):
        r = p["range"]
        step = p.get("step", "")
        step_str = f", step: {step}" if step else ""
        line += f" [Range: {r[0]} to {r[1]}{step_str}]"

    if p.get("options"):
        opts = ", ".join(
            f"{o['value']} ({o['label']})" if o.get('label') != str(o.get('value'))
            else str(o['value'])
            for o in p["options"]
        )
        line += f" [Options: {opts}]"

    return line


def _build_prompt_parameters(params: List[Dict[str, Any]]) -> List[str]:
    parts = []
    parts.append("## Available Parameters\n")
    parts.append("The following parameters can be customized. Each has a type, default value, and constraints.\n")

    # Group by section
    sections: Dict[str, list] = {}
    for p in params:
        sec = p.get("section", "Parameters")
        sections.setdefault(sec, []).append(p)

    for section_name, section_params in sections.items():
        parts.append(f"\n### {section_name}\n")
        for p in section_params:
            parts.append(_format_parameter_line(p))

    return parts


def _build_prompt_instructions(user_request: str) -> List[str]:
    parts = []
    parts.append(f"\n## User's Customization Request\n")
    parts.append(f"> {user_request}\n")

    parts.append("## Instructions\n")
    parts.append(
        "Based on the user's request above, determine which parameters should be changed "
        "from their defaults. Output ONLY a valid JSON object mapping parameter names to "
        "their new values. Rules:\n"
        "1. Only include parameters that need to change from their defaults.\n"
        "2. Respect type constraints (numbers for number params, strings for string params, etc.).\n"
        "3. Respect range constraints — values must be within [min, max].\n"
        "4. For dropdown parameters, use one of the listed option values.\n"
        "5. If the user's request doesn't clearly map to a parameter, use your best judgment.\n"
        "6. Output valid JSON only — no markdown, no explanation, just the JSON object.\n"
    )

    parts.append("## Expected Output Format\n")
    parts.append("```json\n{\n  \"param_name\": value,\n  \"another_param\": \"string_value\"\n}\n```\n")

    return parts


def build_customization_prompt(
    schema: Dict[str, Any],
    user_request: str,
    template_name: Optional[str] = None,
) -> str:
    """
    Build a structured prompt for an AI agent that maps the user's
    natural language request to OpenSCAD parameter values.

    Args:
        schema: The parameter schema from openscad_parser.parse_scad().
        user_request: The user's natural language customization request.
        template_name: Optional name of the template being customized.

    Returns:
        A formatted prompt string for the AI agent.
    """
    prompt_parts = []
    prompt_parts.extend(_build_prompt_header(template_name))
    prompt_parts.extend(_build_prompt_parameters(schema.get("parameters", [])))
    prompt_parts.extend(_build_prompt_instructions(user_request))

    return "\n".join(prompt_parts)



def _coerce_type(key: str, value: Any, expected_type: str) -> Any:
    """Coerce value to expected type."""
    if expected_type == "number":
        value = float(value) if isinstance(value, str) else value
        if isinstance(value, float) and value == int(value):
            value = int(value)
    elif expected_type == "bool":
        if isinstance(value, str):
            value = value.lower() in ("true", "1", "yes")
        else:
            value = bool(value)
    elif expected_type == "string":
        value = str(value)
    return value

def _validate_range(key: str, value: Any, spec: Dict[str, Any], adjusted: Dict[str, Any], expected_type: str) -> Any:
    """Validate numerical value against range constraints."""
    if "range" in spec and expected_type == "number":
        min_val, max_val = spec["range"]
        if value < min_val:
            adjusted[key] = {"from": value, "to": min_val, "reason": f"Below minimum {min_val}"}
            value = min_val
        elif value > max_val:
            adjusted[key] = {"from": value, "to": max_val, "reason": f"Above maximum {max_val}"}
            value = max_val
    return value

def _validate_options(key: str, value: Any, spec: Dict[str, Any], warnings: list) -> Any:
    """Validate value against allowed options."""
    if "options" in spec:
        allowed_values = [o["value"] for o in spec["options"]]
        if value not in allowed_values:
            # Try case-insensitive match for strings
            matched = False
            if isinstance(value, str):
                for av in allowed_values:
                    if isinstance(av, str) and av.lower() == value.lower():
                        value = av
                        matched = True
                        break
            if not matched:
                warnings.append(
                    f"Value '{value}' for '{key}' not in allowed options "
                    f"{allowed_values} — using default."
                )
                raise ValueError("Value not in options")
    return value

def validate_parameters(
    overrides: Dict[str, Any],
    schema: Dict[str, Any],
) -> Dict[str, Any]:
    """
    Validate AI-suggested parameter overrides against the schema constraints.

    Args:
        overrides: Dict of parameter name -> value from AI.
        schema: The full parameter schema.

    Returns:
        Dict with 'valid_params', 'adjusted_params', and 'warnings'.
    """
    params_by_name = {p["name"]: p for p in schema.get("parameters", [])}

    valid = {}
    adjusted = {}
    warnings = []

    for key, value in overrides.items():
        if key not in params_by_name:
            warnings.append(f"Unknown parameter '{key}' — ignored.")
            continue

        spec = params_by_name[key]
        expected_type = spec.get("type", "string")

        # Type coercion
        try:
            value = _coerce_type(key, value, expected_type)
        except (ValueError, TypeError):
            warnings.append(
                f"Could not convert '{key}' value '{value}' to {expected_type} — using default."
            )
            continue

        # Range validation
        value = _validate_range(key, value, spec, adjusted, expected_type)

        # Options validation
        try:
            value = _validate_options(key, value, spec, warnings)
        except ValueError:
            continue

        valid[key] = value

    return {
        "valid_params": valid,
        "adjusted_params": adjusted,
        "warnings": warnings,
        "total_overrides": len(valid),
    }


def merge_with_defaults(
    overrides: Dict[str, Any],
    schema: Dict[str, Any],
) -> Dict[str, Any]:
    """
    Merge validated overrides with schema defaults to produce a complete
    parameter set.

    Args:
        overrides: Validated parameter overrides.
        schema: The full parameter schema.

    Returns:
        Complete parameter dictionary with all params.
    """
    merged = {}
    for p in schema.get("parameters", []):
        name = p["name"]
        if name in overrides:
            merged[name] = overrides[name]
        else:
            merged[name] = p.get("default")
    return merged


def parse_ai_response(response_text: str) -> Optional[Dict[str, Any]]:
    """
    Extract JSON object from an AI response that may contain markdown or
    explanatory text around it.

    Args:
        response_text: Raw text response from AI.

    Returns:
        Parsed JSON dict, or None if parsing fails.
    """
    # Try direct parse first
    try:
        return json.loads(response_text.strip())
    except json.JSONDecodeError:
        pass

    # Try extracting from markdown code block
    code_block_match = re.search(r'```(?:json)?\s*\n?(.*?)\n?```', response_text, re.DOTALL)
    if code_block_match:
        try:
            return json.loads(code_block_match.group(1).strip())
        except json.JSONDecodeError:
            pass

    # Try finding any JSON-like object
    json_match = re.search(r'\{[^{}]*(?:\{[^{}]*\}[^{}]*)*\}', response_text)
    if json_match:
        try:
            return json.loads(json_match.group(0))
        except json.JSONDecodeError:
            pass

    return None


def generate_summary(
    schema: Dict[str, Any],
    overrides: Dict[str, Any],
    validation_result: Dict[str, Any],
) -> str:
    """
    Generate a human-readable summary of the customization.

    Args:
        schema: Parameter schema.
        overrides: The validated parameter overrides.
        validation_result: The validation result dict.

    Returns:
        Markdown-formatted summary string.
    """
    lines = []
    lines.append("## Customization Summary\n")

    valid = validation_result.get("valid_params", {})
    adjusted = validation_result.get("adjusted_params", {})
    warnings = validation_result.get("warnings", [])

    if valid:
        lines.append("### Parameters Changed")
        lines.append("| Parameter | Default | → New Value |")
        lines.append("|-----------|---------|-------------|")

        params_by_name = {p["name"]: p for p in schema.get("parameters", [])}
        for key, value in valid.items():
            default = params_by_name.get(key, {}).get("default", "?")
            note = ""
            if key in adjusted:
                note = f" ⚠️ (adjusted from {adjusted[key]['from']})"
            lines.append(f"| `{key}` | `{default}` | `{value}`{note} |")

    if warnings:
        lines.append("\n### ⚠️ Warnings")
        for w in warnings:
            lines.append(f"- {w}")

    unchanged_count = schema.get("total_parameters", 0) - len(valid)
    lines.append(f"\n*{unchanged_count} parameters kept at defaults.*")

    return "\n".join(lines)


# --- CLI Entry Point ---
if __name__ == "__main__":
    parser = argparse.ArgumentParser(
        description="Generates the AI customization prompt for the given template."
    )
    parser.add_argument("scad_file", help="Path to the OpenSCAD file")
    parser.add_argument(
        "user_request",
        nargs="+",
        help="The user's natural language customization request"
    )

    args = parser.parse_args()

    scad_file = args.scad_file
    user_request = " ".join(args.user_request)

    schema = parse_scad(scad_file, is_file=True)
    prompt = build_customization_prompt(schema, user_request)
    print(prompt)
