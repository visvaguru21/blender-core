"""
OpenSCAD Parser & Parameter Extractor
Parses .scad files to extract customizable parameters with their metadata,
following the standard OpenSCAD Customizer / MakerWorld PMM syntax.
"""

import re
import json
from typing import Dict, List, Any, Optional, Tuple


# --- Constants ---
HIDDEN_SECTION = "[Hidden]"
DEFAULT_SECTION = "Parameters"
FLOAT_RE = r'-?\d+\.?\d*'


def parse_scad(source: str, *, is_file: bool = False) -> Dict[str, Any]:
    """
    Parse an OpenSCAD source (string or file path) and extract all
    customizable parameters with their type, default, range, section, etc.

    Args:
        source: Either raw .scad code string, or a file path if is_file=True.
        is_file: If True, read source from file path.

    Returns:
        Dict with 'parameters' list and 'sections' list.
    """
    if is_file:
        with open(source, 'r') as f:
            code = f.read()
    else:
        code = source

    lines = code.split('\n')
    parameters = []
    sections_seen = []
    current_section = DEFAULT_SECTION
    pending_description = None

    i = 0
    while i < len(lines):
        line = lines[i].strip()

        # --- Section header: /* [Section Name] */ ---
        section_match = re.match(r'/\*\s*\[(.+?)\]\s*\*/', line)
        if section_match:
            current_section = section_match.group(1).strip()
            if current_section not in sections_seen and current_section != "Hidden":
                sections_seen.append(current_section)
            pending_description = None
            i += 1
            continue

        # --- Single-line description comment: // Description text ---
        desc_match = re.match(r'^//\s*(.+)$', line)
        if desc_match and not re.match(r'^//\s*\[', line):
            # This is a description comment for the next variable
            pending_description = desc_match.group(1).strip()
            i += 1
            continue

        # --- Variable assignment: name = value; // [annotation] ---
        var_match = re.match(
            r'^(\w+)\s*=\s*(.+?)\s*;\s*(?://\s*(.*))?$',
            line
        )
        if var_match:
            name = var_match.group(1)
            raw_value = var_match.group(2).strip()
            annotation = var_match.group(3)

            # Skip if in Hidden section
            if current_section == "Hidden":
                pending_description = None
                i += 1
                continue

            param = _parse_variable(name, raw_value, annotation, current_section, pending_description)
            if param:
                parameters.append(param)

            pending_description = None
            i += 1
            continue

        # Reset pending description if we hit a non-comment, non-variable line
        if line and not line.startswith('//') and not line.startswith('/*'):
            pending_description = None

        i += 1

    return {
        "parameters": parameters,
        "sections": sections_seen if sections_seen else [DEFAULT_SECTION],
        "total_parameters": len(parameters),
    }


def _parse_variable(
    name: str,
    raw_value: str,
    annotation: Optional[str],
    section: str,
    description: Optional[str]
) -> Optional[Dict[str, Any]]:
    """
    Parse a single variable assignment into a parameter descriptor.
    """
    param: Dict[str, Any] = {
        "name": name,
        "section": section,
    }

    if description:
        param["description"] = description

    # --- Determine type and default value ---
    value, value_type = _parse_value(raw_value)
    param["default"] = value
    param["type"] = value_type

    # --- Parse annotation (the // [...] comment) ---
    if annotation:
        annotation = annotation.strip()
        ann_info = _parse_annotation(annotation, value_type)
        param.update(ann_info)

    return param


def _parse_value(raw: str) -> Tuple[Any, str]:
    """
    Parse a raw value string into a typed Python value and its type name.
    """
    raw = raw.strip()

    # Boolean
    if raw.lower() in ('true', 'false'):
        return raw.lower() == 'true', "bool"

    # String (quoted)
    str_match = re.match(r'^"(.*)"$', raw)
    if str_match:
        return str_match.group(1), "string"

    # Number (int or float)
    try:
        if '.' in raw:
            return float(raw), "number"
        else:
            return int(raw), "number"
    except ValueError:
        pass

    # Vector / list: [x, y, z]
    if raw.startswith('[') and raw.endswith(']'):
        return raw, "vector"

    # Fallback: treat as string
    return raw, "string"


def _parse_annotation(annotation: str, value_type: str) -> Dict[str, Any]:
    """
    Parse the annotation comment after a variable assignment.
    
    Supported formats:
      [min:max]             → range slider
      [min:step:max]        → stepped range slider
      [val1, val2, val3]    → dropdown (plain values)
      [val1:Label1, ...]    → dropdown (labeled values)
    """
    result: Dict[str, Any] = {}

    # Extract bracket content
    bracket_match = re.match(r'^\[(.+)\](.*)$', annotation)
    if not bracket_match:
        # No bracket annotation — treat entire annotation as description
        if annotation and not annotation.startswith('['):
            result["description"] = annotation
        return result

    bracket_content = bracket_match.group(1).strip()
    extra_text = bracket_match.group(2).strip()
    if extra_text:
        result["description"] = extra_text

    # --- Range: [min:max] or [min:step:max] ---
    range_result = _parse_range_annotation(bracket_content)
    if range_result:
        result.update(range_result)
        return result

    # --- Dropdown ---
    dropdown_result = _parse_dropdown_annotation(bracket_content)
    if dropdown_result:
        result.update(dropdown_result)
        return result

    return result


def _parse_range_annotation(bracket_content: str) -> Optional[Dict[str, Any]]:
    """Parse range or stepped range annotation."""
    range_match = re.match(
        f'^({FLOAT_RE})\\s*:\\s*({FLOAT_RE})$',
        bracket_content
    )
    if range_match:
        return {
            "range": [_to_number(range_match.group(1)), _to_number(range_match.group(2))],
            "input_type": "slider"
        }

    stepped_match = re.match(
        f'^({FLOAT_RE})\\s*:\\s*({FLOAT_RE})\\s*:\\s*({FLOAT_RE})$',
        bracket_content
    )
    if stepped_match:
        return {
            "range": [_to_number(stepped_match.group(1)), _to_number(stepped_match.group(3))],
            "step": _to_number(stepped_match.group(2)),
            "input_type": "slider"
        }
    return None


def _parse_dropdown_annotation(bracket_content: str) -> Optional[Dict[str, Any]]:
    """Parse dropdown annotation with or without labels."""
    items = [item.strip() for item in bracket_content.split(',')]

    has_labels = any(':' in item for item in items)
    if has_labels:
        options = []
        for item in items:
            if ':' in item:
                parts = item.split(':', 1)
                val = parts[0].strip()
                label = parts[1].strip()
                options.append({"value": _auto_cast(val), "label": label})
            else:
                val = item.strip()
                options.append({"value": _auto_cast(val), "label": val})
        return {
            "options": options,
            "input_type": "dropdown"
        }

    if len(items) > 1:
        options = []
        for item in items:
            val = item.strip().strip('"')
            options.append({"value": _auto_cast(val), "label": str(val)})
        return {
            "options": options,
            "input_type": "dropdown"
        }

    return None


def _to_number(s: str) -> float:
    """Convert string to int or float."""
    s = s.strip()
    if '.' in s:
        return float(s)
    return int(s)


def _auto_cast(val: str) -> Any:
    """Try to cast a string to number, bool, or leave as string."""
    val = val.strip()
    if val.lower() in ('true', 'false'):
        return val.lower() == 'true'
    try:
        if '.' in val:
            return float(val)
        return int(val)
    except ValueError:
        return val


def format_parameters_table(params: Dict[str, Any]) -> str:
    """
    Format extracted parameters as a readable markdown table.
    """
    lines = []
    lines.append("| Parameter | Type | Default | Range/Options | Section |")
    lines.append("|-----------|------|---------|---------------|---------|")

    for p in params.get("parameters", []):
        name = p["name"]
        ptype = p.get("type", "?")
        default = p.get("default", "")
        section = p.get("section", "")

        # Format range/options
        constraint = ""
        if "range" in p:
            r = p["range"]
            step_str = f" step {p['step']}" if "step" in p else ""
            constraint = f"{r[0]}–{r[1]}{step_str}"
        elif "options" in p:
            constraint = ", ".join(o["label"] for o in p["options"])

        lines.append(f"| `{name}` | {ptype} | `{default}` | {constraint} | {section} |")

    return "\n".join(lines)


# --- CLI Entry Point ---
if __name__ == "__main__":
    import sys
    if len(sys.argv) < 2:
        print("Usage: python openscad_parser.py <path_to_scad_file>")
        print("       Extracts customizable parameters from an OpenSCAD file.")
        sys.exit(1)

    scad_path = sys.argv[1]
    result = parse_scad(scad_path, is_file=True)
    print(json.dumps(result, indent=2))
    print("\n" + format_parameters_table(result))
