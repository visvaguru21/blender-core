"""
ParamaCraft Parametric Modeling & Customizer Suite for blender-core.
Interactive visual parametric CAD, manifold mesh validation, Bambu Lab P1S 3MF export,
and headless Bambu Studio slicing verification.
"""

from blender_core.paramacraft.models import (
    ParameterType,
    ParameterDefinition,
    ParameterSection,
    TemplateMetadata,
    BuildResult,
    CustomizationRequest,
)
from blender_core.paramacraft.engine import ParamacraftEngine
from blender_core.paramacraft.catalog import TemplateCatalog
from blender_core.paramacraft.exporter import ParamacraftExporter
from blender_core.paramacraft.slicer_bridge import ParamacraftSlicerBridge

__all__ = [
    "ParameterType",
    "ParameterDefinition",
    "ParameterSection",
    "TemplateMetadata",
    "BuildResult",
    "CustomizationRequest",
    "ParamacraftEngine",
    "TemplateCatalog",
    "ParamacraftExporter",
    "ParamacraftSlicerBridge",
]
