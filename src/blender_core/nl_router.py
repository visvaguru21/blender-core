"""
NL Router (O9) – map natural-language requests to skills and backends.

This module provides a simple rule-based router that:
- Detects intent (design, optimize, print, quote, etc.)
- Selects the best backend (openscad, build123d, blender, fusion)
- Suggests the right skill script (paramacraft.py, print_opt.py, etc.)

In a fuller implementation, this could use an LLM or a small classifier.
For now, it uses keyword heuristics and spec hints.
"""

from typing import Any, Dict, List, Optional, Tuple

BACKENDS = ["openscad", "build123d", "blender", "fusion"]
SKILLS = ["paramacraft", "print_opt", "model_qa", "blueprint_skill", "lithophane-generation"]

def detect_intent(text: str) -> str:
    """
    Detect high-level intent from user text.

    Intents:
      - lithophane: image-to-3d translucent backlit carving / photo print
      - design: create/modify a parametric part
      - optimize: improve print time / filament usage
      - qa: check geometry, watertightness, printability
      - blueprint: generate drawing / DXF
      - quote: estimate cost / time
      - unknown: fallback
    """
    t = text.lower()

    if any(k in t for k in ["lithophane", "photo to 3d", "image to 3d", "backlit relief", "nightlight", "photo lamp"]):
        return "lithophane"
    if any(k in t for k in ["design", "model", "part", "create", "generate", "parametric"]):
        return "design"
    if any(k in t for k in ["optimize", "print time", "filament", "support", "infill"]):
        return "optimize"
    if any(k in t for k in ["qa", "check", "validate", "watertight", "printable"]):
        return "qa"
    if any(k in t for k in ["blueprint", "drawing", "dxf", "technical drawing"]):
        return "blueprint"
    if any(k in t for k in ["quote", "cost", "estimate", "price"]):
        return "quote"

    return "unknown"

def select_backend(text: str, spec: Optional[Dict[str, Any]] = None) -> str:
    """
    Select CAD backend based on text and optional spec.

    Heuristics:
      - Lithophanes route to Blender
      - Explicit mentions of openscad, build123d, blender, fusion
      - Spec's backend field if present
      - Fallback to "openscad" for simple parametric parts
    """
    t = text.lower()

    if detect_intent(text) == "lithophane" or "lithophane" in t:
        return "blender"

    if spec and spec.get("backend") in BACKENDS:
        return spec["backend"]

    if "openscad" in t:
        return "openscad"
    if "build123d" in t or "cadquery" in t:
        return "build123d"
    if "blender" in t:
        return "blender"
    if "fusion" in t or "autodesk" in t:
        return "fusion"

    # Default to openscad for parametric design
    return "openscad"

def suggest_skills(intent: str) -> List[str]:
    """
    Suggest relevant skills based on intent.

    Returns a list of skill names (without .py).
    """
    if intent == "lithophane":
        return ["lithophane-generation", "blender-verified-workflow"]
    if intent == "design":
        return ["paramacraft", "blueprint_skill"]
    if intent == "optimize":
        return ["print_opt"]
    if intent == "qa":
        return ["model_qa", "paramacraft"]
    if intent == "blueprint":
        return ["blueprint_skill"]
    if intent == "quote":
        return ["print_opt"]  # uses slicing metrics for cost estimate
    return ["paramacraft"]

def route_request(text: str, spec: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    """
    Main routing function: given NL text and optional spec, return a plan.

    Returns a dict with:
      - intent: detected intent
      - backend: selected backend
      - skills: suggested skills
      - notes: any extra guidance
    """
    intent = detect_intent(text)
    backend = select_backend(text, spec)
    skills = suggest_skills(intent)

    notes = []
    if intent == "unknown":
        notes.append("Intent unclear; defaulting to design flow.")
    if backend == "openscad":
        notes.append("Using OpenSCAD backend for parametric design.")

    return {
        "intent": intent,
        "backend": backend,
        "skills": skills,
        "notes": notes,
    }
