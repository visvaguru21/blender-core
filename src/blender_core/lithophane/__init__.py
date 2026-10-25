"""High-quality production-grade image-to-lithophane engine for blender-core."""

from .spec import (
    AspectMode,
    ButtressSpec,
    ColorMode,
    FilamentProfile,
    LithophaneSpec,
    MountType,
    ShapeType,
    SocketSpec,
)
from .filament_db import (
    get_filament_profile,
    list_filament_profiles,
    register_filament_profile,
)
from .optical_dsp import (
    apply_beer_lambert_mapping,
    apply_thickness_error_diffusion,
    load_and_resample_image,
    process_image_to_thickness,
    richardson_lucy_deconvolution,
)
from .color_engine import decompose_cmykw_layers
from .mesh_engine import (
    generate_curved_arc_mesh,
    generate_cylinder_mesh,
    generate_flat_mesh,
    generate_circular_flat_mesh,
    generate_globe_mesh,
    generate_lithophane_mesh,
)
from .slicer_bambu import build_3mf_package, export_binary_stl
from .calibration import (
    export_calibration_card_stl,
    generate_step_wedge_card,
    solve_extinction_coefficient,
)
from .qa import audit_mesh, audit_stl, audit_3mf
from .presets import get_preset_catalog, get_selectable_preset

try:
    from .blender_builder import (
        audit_lithophane_evaluated_geometry,
        build_lithophane_in_blender,
        setup_dual_lighting_and_render_evidence,
    )
except ImportError:
    # Handle environment where bpy is not directly imported
    build_lithophane_in_blender = None
    setup_dual_lighting_and_render_evidence = None
    audit_lithophane_evaluated_geometry = None

__all__ = [
    "AspectMode",
    "ButtressSpec",
    "ColorMode",
    "FilamentProfile",
    "LithophaneSpec",
    "MountType",
    "ShapeType",
    "SocketSpec",
    "get_filament_profile",
    "list_filament_profiles",
    "register_filament_profile",
    "load_and_resample_image",
    "richardson_lucy_deconvolution",
    "apply_beer_lambert_mapping",
    "apply_thickness_error_diffusion",
    "process_image_to_thickness",
    "decompose_cmykw_layers",
    "generate_lithophane_mesh",
    "generate_flat_mesh",
    "generate_circular_flat_mesh",
    "generate_curved_arc_mesh",
    "generate_cylinder_mesh",
    "generate_globe_mesh",
    "export_binary_stl",
    "build_3mf_package",
    "generate_step_wedge_card",
    "solve_extinction_coefficient",
    "export_calibration_card_stl",
    "audit_mesh",
    "audit_stl",
    "audit_3mf",
    "get_preset_catalog",
    "get_selectable_preset",
    "build_lithophane_in_blender",
    "setup_dual_lighting_and_render_evidence",
    "audit_lithophane_evaluated_geometry",
]
