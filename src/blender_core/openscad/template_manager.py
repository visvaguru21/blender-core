"""
Template Manager for OpenSCAD Parametric Models
Handles saving, loading, listing, and managing .scad templates
with metadata and version tracking.
"""

from __future__ import annotations

import json
import os
import time
from typing import Any

from blender_core.openscad.openscad_parser import format_parameters_table, parse_scad

# --- Configuration ---
TEMPLATES_DIR = os.path.join(os.path.dirname(__file__), "Blender-AI-OS", "templates")
CATALOG_FILE = os.path.join(TEMPLATES_DIR, "catalog.json")
USER_TEMPLATES_DIR = os.path.join(TEMPLATES_DIR, "user")
EXAMPLES_DIR = os.path.join(TEMPLATES_DIR, "examples")


def _ensure_dirs():
    """Create template directory structure if needed."""
    os.makedirs(USER_TEMPLATES_DIR, exist_ok=True)
    os.makedirs(EXAMPLES_DIR, exist_ok=True)


def _load_catalog() -> dict[str, Any]:
    """Load the template catalog registry."""
    if os.path.isfile(CATALOG_FILE):
        with open(CATALOG_FILE, "r") as f:
            return json.load(f)
    return {"templates": [], "version": 1}


def _save_catalog(catalog: dict[str, Any]):
    """Save the template catalog registry."""
    _ensure_dirs()
    with open(CATALOG_FILE, "w") as f:
        json.dump(catalog, f, indent=2)


def list_templates(include_params: bool = False) -> list[dict[str, Any]]:
    """
    List all available templates (examples + user-saved).

    Args:
        include_params: If True, parse each template and include parameter details.

    Returns:
        List of template info dicts.
    """
    _ensure_dirs()
    templates = []

    catalog = _load_catalog()
    catalog_map = {
        entry.get("filename"): entry
        for entry in catalog.get("templates", [])
        if entry.get("filename")
    }

    # Scan example templates
    for scad_dir in [EXAMPLES_DIR, USER_TEMPLATES_DIR]:
        category = "example" if scad_dir == EXAMPLES_DIR else "user"
        if not os.path.isdir(scad_dir):
            continue

        for filename in sorted(os.listdir(scad_dir)):
            if not filename.endswith(".scad"):
                continue

            filepath = os.path.join(scad_dir, filename)
            info = {
                "name": os.path.splitext(filename)[0],
                "filename": filename,
                "path": filepath,
                "category": category,
                "size_bytes": os.path.getsize(filepath),
            }

            # Check catalog for metadata
            entry = catalog_map.get(filename)
            if entry:
                info.update(
                    {
                        "description": entry.get("description", ""),
                        "source_url": entry.get("source_url", ""),
                        "tags": entry.get("tags", []),
                    }
                )

            if include_params:
                try:
                    schema = parse_scad(filepath, is_file=True)
                    info["parameter_count"] = schema.get("total_parameters", 0)
                    info["sections"] = schema.get("sections", [])
                    info["parameters_table"] = format_parameters_table(schema)
                except Exception as e:
                    info["parse_error"] = str(e)

            templates.append(info)

    return templates


def save_template(
    code: str,
    name: str,
    description: str = "",
    source_url: str = "",
    tags: list[str] | None = None,
    overwrite: bool = False,
) -> dict[str, Any]:
    """
    Save a .scad template to the user templates directory.

    Args:
        code: OpenSCAD source code string.
        name: Template name (used as filename base).
        description: Human-readable description.
        source_url: Source URL (e.g., MakerWorld link).
        tags: Optional tags for categorization.
        overwrite: Whether to overwrite if exists.

    Returns:
        Dict with status and path.
    """
    _ensure_dirs()

    # Sanitize name for filename
    safe_name = "".join(c if c.isalnum() or c in ("_", "-") else "_" for c in name)
    filename = f"{safe_name}.scad"
    filepath = os.path.join(USER_TEMPLATES_DIR, filename)

    if os.path.exists(filepath) and not overwrite:
        return {
            "status": "error",
            "message": f"Template '{name}' already exists. Set overwrite=True to replace.",
        }

    # Write the .scad file
    with open(filepath, "w") as f:
        f.write(code)

    # Parse to get parameter info
    schema = parse_scad(code)

    # Update catalog
    catalog = _load_catalog()
    # Remove existing entry if overwriting
    catalog["templates"] = [
        t for t in catalog.get("templates", []) if t.get("filename") != filename
    ]

    catalog["templates"].append(
        {
            "name": name,
            "filename": filename,
            "description": description,
            "source_url": source_url,
            "tags": tags or [],
            "parameter_count": schema.get("total_parameters", 0),
            "sections": schema.get("sections", []),
            "saved_at": time.strftime("%Y-%m-%dT%H:%M:%S"),
        }
    )
    _save_catalog(catalog)

    return {
        "status": "success",
        "path": filepath,
        "parameter_count": schema.get("total_parameters", 0),
        "schema": schema,
    }


def get_template(name: str) -> dict[str, Any] | None:
    """
    Get a template by name. Searches examples first, then user templates.

    Returns:
        Dict with path, code, and schema, or None if not found.
    """
    exact_filename = f"{name}.scad"

    for scad_dir in [EXAMPLES_DIR, USER_TEMPLATES_DIR]:
        # Fast path: Check if the exact filename exists
        exact_filepath = os.path.join(scad_dir, exact_filename)
        if os.path.exists(exact_filepath):
            with open(exact_filepath, 'r') as f:
                code = f.read()
            schema = parse_scad(code)
            return {
                "name": name,
                "path": exact_filepath,
                "code": code,
                "schema": schema,
            }

        # Slow path: Fallback to case-insensitive search if directory exists
        if not os.path.isdir(scad_dir):
            continue

        for filename in os.listdir(scad_dir):
            basename = os.path.splitext(filename)[0]
            if basename.lower() == name.lower() and filename.endswith(".scad"):
                filepath = os.path.join(scad_dir, filename)
                with open(filepath, "r") as f:
                    code = f.read()
                schema = parse_scad(code)
                return {
                    "name": basename,
                    "path": filepath,
                    "code": code,
                    "schema": schema,
                }

    return None


def delete_template(name: str) -> dict[str, Any]:
    """Delete a user template by name. Cannot delete example templates."""
    safe_name = "".join(c if c.isalnum() or c in ("_", "-") else "_" for c in name)
    filename = f"{safe_name}.scad"
    filepath = os.path.join(USER_TEMPLATES_DIR, filename)

    if not os.path.exists(filepath):
        return {"status": "error", "message": f"User template '{name}' not found."}

    os.remove(filepath)

    # Remove from catalog
    catalog = _load_catalog()
    catalog["templates"] = [
        t for t in catalog.get("templates", []) if t.get("filename") != filename
    ]
    _save_catalog(catalog)

    return {"status": "success", "message": f"Deleted template '{name}'."}


def export_customized_scad(
    scad_path: str,
    overrides: dict[str, Any],
    output_path: str | None = None,
) -> dict[str, Any]:
    """
    Export a .scad file with modified default values, ready for MakerWorld upload.

    This rewrites the variable defaults in the .scad source to match the overrides,
    so when someone opens the file, they see the customized values as defaults.

    Args:
        scad_path: Path to the original .scad file.
        overrides: Parameter overrides to bake in as new defaults.
        output_path: Where to save the modified file.

    Returns:
        Dict with status and output path.
    """
    import re

    with open(scad_path, "r") as f:
        code = f.read()

    for param_name, new_value in overrides.items():
        # Match: param_name = old_value; // optional comment
        pattern = rf"^({re.escape(param_name)}\s*=\s*)(.+?)(\s*;.*)$"

        def replacer(match):
            prefix = match.group(1)
            suffix = match.group(3)
            if isinstance(new_value, str):
                formatted = f'"{new_value}"'
            elif isinstance(new_value, bool):
                formatted = "true" if new_value else "false"
            else:
                formatted = str(new_value)
            return f"{prefix}{formatted}{suffix}"

        code = re.sub(pattern, replacer, code, flags=re.MULTILINE)

    if output_path is None:
        base = os.path.splitext(scad_path)[0]
        output_path = f"{base}_customized.scad"

    with open(output_path, "w") as f:
        f.write(code)

    return {"status": "success", "output_path": output_path}


def format_template_list(templates: list[dict[str, Any]]) -> str:
    """Format template list as a markdown table."""
    lines = []
    lines.append("| # | Name | Category | Params | Description |")
    lines.append("|---|------|----------|--------|-------------|")

    for i, t in enumerate(templates, 1):
        name = t.get("name", "?")
        cat = t.get("category", "?")
        params = t.get("parameter_count", "?")
        desc = t.get("description", "")[:60]
        lines.append(f"| {i} | `{name}` | {cat} | {params} | {desc} |")

    return "\n".join(lines)


# --- CLI Entry Point ---
if __name__ == "__main__":
    import sys

    _ensure_dirs()

    if len(sys.argv) < 2:
        print("Usage:")
        print("  python template_manager.py list          — List all templates")
        print("  python template_manager.py get <name>    — Get template details")
        print(
            "  python template_manager.py save <file>   — Save a .scad file as user template"
        )
        sys.exit(0)

    cmd = sys.argv[1]

    if cmd == "list":
        templates = list_templates(include_params=True)
        if templates:
            print(format_template_list(templates))
        else:
            print(
                "No templates found. Add .scad files to templates/examples/ or templates/user/"
            )

    elif cmd == "get" and len(sys.argv) > 2:
        name = sys.argv[2]
        t = get_template(name)
        if t:
            print(f"Template: {t['name']}")
            print(f"Path: {t['path']}")
            print(f"Parameters: {t['schema'].get('total_parameters', 0)}")
            print("\n" + format_parameters_table(t["schema"]))
        else:
            print(f"Template '{name}' not found.")

    elif cmd == "save" and len(sys.argv) > 2:
        filepath = sys.argv[2]
        with open(filepath, "r") as f:
            code = f.read()
        name = os.path.splitext(os.path.basename(filepath))[0]
        result = save_template(code, name)
        print(json.dumps(result, indent=2))
