"""
Minimal Spec Wizard (O3) – ask a few questions to refine the part spec.

This wizard is intentionally simple:
- Ask for part type / function
- Ask for key dimensions
- Ask for printer constraints
- Ask for fit/clearance preferences

It outputs a PartSpec dict that can be validated with blender_core.spec.
"""

from typing import Any, Dict, List, Optional

def ask_text(prompt: str, default: Optional[str] = None) -> str:
    """Ask a text question, optionally with a default."""
    if default:
        full_prompt = f"{prompt} [{default}]: "
    else:
        full_prompt = f"{prompt}: "
    value = input(full_prompt).strip()
    return value if value else (default or "")

def ask_number(prompt: str, default: Optional[float] = None) -> float:
    """Ask a numeric question, optionally with a default."""
    while True:
        if default is not None:
            full_prompt = f"{prompt} [{default}]: "
        else:
            full_prompt = f"{prompt}: "
        value = input(full_prompt).strip()
        if not value and default is not None:
            return default
        try:
            return float(value)
        except ValueError:
            print("  Please enter a valid number.")

def ask_choice(prompt: str, choices: List[str], default: Optional[str] = None) -> str:
    """Ask the user to pick from a list of choices."""
    while True:
        if default:
            choices_str = "/".join(choices) + f" [{default}]"
        else:
            choices_str = "/".join(choices)
        full_prompt = f"{prompt} ({choices_str}): "
        value = input(full_prompt).strip().lower()
        if not value and default:
            return default
        if value in [c.lower() for c in choices]:
            return value
        print("  Invalid choice; try again.")

def run_wizard() -> Dict[str, Any]:
    """
    Run the minimal wizard and return a PartSpec dict.

    The returned dict is designed to be validated with
    blender_core.spec.validate_spec().
    """
    print("\n=== Minimal Part Spec Wizard ===\n")

    part_id = ask_text("Part ID (e.g. desk-bin-001)", default="wizard-part-001")
    backend = ask_choice(
        "CAD backend",
        choices=["openscad", "build123d", "blender", "fusion"],
        default="openscad",
    )

    print("\nKey dimensions (mm):")
    length = ask_number("  Length (X)", default=100.0)
    width = ask_number("  Width (Y)", default=50.0)
    height = ask_number("  Height (Z)", default=20.0)

    print("\nPrinter constraints:")
    printer_model = ask_text("  Printer model", default="Ender 3")
    nozzle_mm = ask_number("  Nozzle diameter (mm)", default=0.4)
    bed_x = int(ask_number("  Bed X (mm)", default=220.0))
    bed_y = int(ask_number("  Bed Y (mm)", default=220.0))
    bed_z = int(ask_number("  Bed Z (mm)", default=250.0))

    print("\nClearances (FDM defaults):")
    screw_clearance_mm = ask_number("  Screw/bolt clearance (mm)", default=0.3)
    press_fit_mm = ask_number("  Press-fit allowance (mm)", default=0.15)
    sliding_fit_mm = ask_number("  Sliding-fit allowance (mm)", default=0.25)

    print("\nOptional:")
    template_id = ask_text("  Catalog template ID (or leave blank)", default="")
    notes = ask_text("  Notes", default="")

    spec: Dict[str, Any] = {
        "id": part_id,
        "backend": backend,
        "dimensions": {
            "length_mm": length,
            "width_mm": width,
            "height_mm": height,
        },
        "clearances": {
            "screw_clearance_mm": screw_clearance_mm,
            "press_fit_mm": press_fit_mm,
            "sliding_fit_mm": sliding_fit_mm,
        },
        "printer": {
            "model": printer_model,
            "nozzle_mm": nozzle_mm,
            "bed_mm": [bed_x, bed_y, bed_z],
        },
    }

    if template_id:
        spec["template_id"] = template_id
    if notes:
        spec["notes"] = notes

    print("\n=== Generated Spec ===")
    import json
    print(json.dumps(spec, indent=2))
    print("\nYou can save this JSON and pass it to 'cad spec --spec-json ...'.\n")

    return spec

if __name__ == "__main__":
    run_wizard()
