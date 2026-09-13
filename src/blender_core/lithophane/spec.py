"""Specification schemas for high-quality production-grade lithophanes."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from enum import Enum
import json
from pathlib import Path
from typing import Any, Dict, Optional, Tuple, Union


class ShapeType(str, Enum):
    FLAT = "flat"
    CURVED_ARC = "curved_arc"
    CYLINDER = "cylinder"
    GLOBE = "globe"


class MountType(str, Enum):
    NONE = "none"
    FRAME_BORDER = "frame_border"
    CHAMFER = "chamfer"
    DUAL_RAIL_REBATE = "dual_rail_rebate"
    C7_NIGHTLIGHT = "c7_nightlight"
    PUCK_60MM = "puck_60mm"


class ColorMode(str, Enum):
    MONOCHROME = "monochrome"
    CMYKW_SUBTRACTIVE = "cmykw_subtractive"


@dataclass
class FilamentProfile:
    """Empirical optical and thermal parameters for a specific filament."""
    filament_id: str
    name: str
    ior: float = 1.46
    extinction_coeff_mu: float = 1.38
    scattering_albedo: float = 0.82
    recommended_t_min: float = 0.72
    recommended_t_max: float = 2.64
    recommended_layer_height: float = 0.08
    color_hex: str = "#FFFFFF"

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> FilamentProfile:
        return cls(**{k: v for k, v in data.items() if k in cls.__dataclass_fields__})


@dataclass
class ButtressSpec:
    """Stabilizer gusset parameters for tall aspect ratio flat lithophanes."""
    enabled: bool = True
    taper_angle_deg: float = 15.0
    min_aspect_ratio: float = 1.2
    thickness_mm: float = 2.0
    depth_ratio: float = 0.25  # Max backward fin extension as fraction of width


@dataclass
class SocketSpec:
    """Standardized mechanical mounting interface dimensions."""
    mount_type: MountType = MountType.FRAME_BORDER
    c7_outer_diameter_mm: float = 28.0
    c7_bayonet_tab_depth_mm: float = 2.5
    puck_diameter_mm: float = 60.5
    puck_depth_mm: float = 12.0
    cable_slot_width_mm: float = 4.5
    rebate_depth_mm: float = 1.5
    rebate_width_mm: float = 2.0


@dataclass
class LithophaneSpec:
    """Full operational specification for generating a production-grade lithophane."""
    shape: ShapeType = ShapeType.FLAT
    width_mm: float = 100.0
    height_mm: float = 100.0
    radius_mm: float = 60.0
    arc_angle_deg: float = 120.0
    min_thickness_mm: float = 0.8
    max_thickness_mm: float = 3.0
    layer_height_mm: float = 0.08
    pitch_mm: float = 0.15

    # Optical DSP settings
    filament_id: str = "bambu_pla_basic_white"
    optical_gamma: float = 2.0
    enable_deconvolution: bool = True
    psf_sigma_mm: float = 0.35
    rl_iterations: int = 8
    enable_dithering: bool = True

    # Color Lithophane settings
    color_mode: ColorMode = ColorMode.MONOCHROME
    color_layer_thickness_mm: float = 0.08
    white_base_thickness_mm: float = 0.80

    # Framing and Mounting
    mount_type: MountType = MountType.FRAME_BORDER
    border_width_mm: float = 3.0
    frame_thickness_mm: float = 3.0
    socket: SocketSpec = field(default_factory=SocketSpec)

    # Dynamic Stabilizers
    buttress: ButtressSpec = field(default_factory=ButtressSpec)
    add_mouse_ears: bool = True
    mouse_ear_diameter_mm: float = 20.0
    mouse_ear_thickness_mm: float = 0.2

    def to_dict(self) -> Dict[str, Any]:
        d = asdict(self)
        d["shape"] = self.shape.value
        d["mount_type"] = self.mount_type.value
        d["color_mode"] = self.color_mode.value
        d["socket"]["mount_type"] = self.socket.mount_type.value
        return d

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> LithophaneSpec:
        raw = dict(data)
        if "shape" in raw and isinstance(raw["shape"], str):
            raw["shape"] = ShapeType(raw["shape"])
        if "mount_type" in raw and isinstance(raw["mount_type"], str):
            raw["mount_type"] = MountType(raw["mount_type"])
        if "color_mode" in raw and isinstance(raw["color_mode"], str):
            raw["color_mode"] = ColorMode(raw["color_mode"])
        if "buttress" in raw and isinstance(raw["buttress"], dict):
            raw["buttress"] = ButtressSpec(**raw["buttress"])
        if "socket" in raw and isinstance(raw["socket"], dict):
            s_dict = dict(raw["socket"])
            if "mount_type" in s_dict and isinstance(s_dict["mount_type"], str):
                s_dict["mount_type"] = MountType(s_dict["mount_type"])
            raw["socket"] = SocketSpec(**s_dict)
        return cls(**{k: v for k, v in raw.items() if k in cls.__dataclass_fields__})

    def validate(self) -> None:
        """Enforces physical manufacturability bounds."""
        if self.width_mm <= 0 or self.height_mm <= 0:
            raise ValueError(f"Width ({self.width_mm}) and height ({self.height_mm}) must be positive")
        if self.min_thickness_mm < 0.4:
            raise ValueError(f"min_thickness_mm ({self.min_thickness_mm}) below minimum printable skin (0.4mm)")
        if self.max_thickness_mm <= self.min_thickness_mm:
            raise ValueError(f"max_thickness_mm ({self.max_thickness_mm}) must exceed min_thickness_mm ({self.min_thickness_mm})")
        if self.layer_height_mm <= 0.02 or self.layer_height_mm > 0.30:
            raise ValueError(f"layer_height_mm ({self.layer_height_mm}) must be in range [0.02, 0.30] mm")
        if self.pitch_mm <= 0.05:
            raise ValueError(f"pitch_mm ({self.pitch_mm}) is too fine, risks memory exhaustion")
        if self.shape == ShapeType.CURVED_ARC:
            if self.radius_mm <= 0:
                raise ValueError(f"radius_mm ({self.radius_mm}) must be positive for curved arc")
            if not (10.0 <= self.arc_angle_deg <= 360.0):
                raise ValueError(f"arc_angle_deg ({self.arc_angle_deg}) must be in [10, 360] degrees")
