"""Specification schemas for high-quality production-grade lithophanes."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from enum import Enum
import json
from pathlib import Path
import math
from typing import Any, Dict, Optional


class ShapeType(str, Enum):
    FLAT = "flat"
    CIRCULAR_FLAT = "circular_flat"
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


class AspectMode(str, Enum):
    """How the photograph is fitted to the requested image area."""

    PRESERVE = "preserve"
    CROP = "crop"
    STRETCH_LEGACY = "stretch_legacy"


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
    calibration_status: str = "uncalibrated_estimate"
    provenance: str = "Catalog starting estimate; measure a printed transmission wedge for this spool"

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> FilamentProfile:
        return cls(**{k: v for k, v in data.items() if k in cls.__dataclass_fields__})


@dataclass
class ButtressSpec:
    """Stabilizer gusset parameters for tall aspect ratio flat lithophanes."""
    enabled: bool = False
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
    spec_version: int = 2
    algorithm_version: str = "lithophane-v2"
    preset_id: Optional[str] = None
    preset_version: Optional[int] = None
    lamp_adapter_id: Optional[str] = None
    shape: ShapeType = ShapeType.FLAT
    width_mm: float = 100.0
    height_mm: float = 100.0
    radius_mm: float = 60.0
    arc_angle_deg: float = 120.0
    min_thickness_mm: float = 0.8
    max_thickness_mm: float = 3.0
    layer_height_mm: float = 0.08
    # 0.25 mm is the reliable default for a 90x120 mm panel; finer sampling
    # remains available explicitly but increases mesh size and render memory.
    pitch_mm: float = 0.25
    adaptive_max_thickness_error_mm: Optional[float] = None

    # Optical DSP settings
    filament_id: str = "generic_lithophane_pla_white"
    calibration_profile: Optional[Dict[str, Any]] = None
    optical_gamma: float = 2.0
    exposure_ev: float = 0.0
    black_point: float = 0.0
    white_point: float = 1.0
    tone_gamma: float = 1.0
    photo_treatment: str = "neutral"
    aspect_mode: AspectMode = AspectMode.PRESERVE
    rotation_deg: int = 0  # Clockwise after EXIF orientation.
    mirror_horizontal: bool = False  # Mirror as viewed from the relief side.
    enable_deconvolution: bool = False
    psf_sigma_mm: float = 0.35
    rl_iterations: int = 8
    enable_dithering: bool = False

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
    add_mouse_ears: bool = False
    mouse_ear_diameter_mm: float = 20.0
    mouse_ear_thickness_mm: float = 0.2
    printer_volume_mm: Optional[Dict[str, float]] = None
    brim_width_mm: float = 0.0
    nozzle_diameter_mm: float = 0.4

    def estimate_panel_resources(self) -> Dict[str, int]:
        """Exact regular-grid counts for released flat/arc panels, before optional adapters."""
        image_cols = math.ceil(self.width_mm / self.pitch_mm) + 1
        image_rows = math.ceil(self.height_mm / self.pitch_mm) + 1
        border = (
            math.ceil(self.border_width_mm / self.pitch_mm)
            if self.mount_type == MountType.FRAME_BORDER and self.border_width_mm > 0 else 0
        )
        cols, rows = image_cols + 2 * border, image_rows + 2 * border
        faces = 4 * (cols - 1) * (rows - 1) + 4 * (cols + rows - 2)
        return {
            "image_cols": image_cols, "image_rows": image_rows,
            "mesh_cols": cols, "mesh_rows": rows,
            "mesh_points": cols * rows,
            "vertices": 2 * cols * rows,
            "triangles": faces,
            "binary_stl_bytes": 84 + 50 * faces,
        }

    def to_dict(self) -> Dict[str, Any]:
        d = asdict(self)
        d["shape"] = self.shape.value
        d["mount_type"] = self.mount_type.value
        d["color_mode"] = self.color_mode.value
        d["aspect_mode"] = self.aspect_mode.value
        d["socket"]["mount_type"] = self.socket.mount_type.value
        return d

    @classmethod
    def from_dict(cls, data: Dict[str, Any], *, strict: bool = True) -> LithophaneSpec:
        if not isinstance(data, dict):
            raise TypeError("Lithophane specification must be a JSON object")
        raw = dict(data)
        allowed = set(cls.__dataclass_fields__)
        unknown = sorted(set(raw) - allowed)
        if strict and unknown:
            raise ValueError(f"Unknown lithophane setting(s): {', '.join(unknown)}")
        if "shape" in raw and isinstance(raw["shape"], str):
            raw["shape"] = ShapeType(raw["shape"])
        if "mount_type" in raw and isinstance(raw["mount_type"], str):
            raw["mount_type"] = MountType(raw["mount_type"])
        if "color_mode" in raw and isinstance(raw["color_mode"], str):
            raw["color_mode"] = ColorMode(raw["color_mode"])
        if "aspect_mode" in raw and isinstance(raw["aspect_mode"], str):
            raw["aspect_mode"] = AspectMode(raw["aspect_mode"])
        if "buttress" in raw and isinstance(raw["buttress"], dict):
            extra = sorted(set(raw["buttress"]) - set(ButtressSpec.__dataclass_fields__))
            if strict and extra:
                raise ValueError(f"Unknown buttress setting(s): {', '.join(extra)}")
            raw["buttress"] = ButtressSpec(**{
                k: v for k, v in raw["buttress"].items() if k in ButtressSpec.__dataclass_fields__
            })
        if "socket" in raw and isinstance(raw["socket"], dict):
            s_dict = dict(raw["socket"])
            extra = sorted(set(s_dict) - set(SocketSpec.__dataclass_fields__))
            if strict and extra:
                raise ValueError(f"Unknown socket setting(s): {', '.join(extra)}")
            if "mount_type" in s_dict and isinstance(s_dict["mount_type"], str):
                s_dict["mount_type"] = MountType(s_dict["mount_type"])
            raw["socket"] = SocketSpec(**s_dict)
        spec = cls(**{k: v for k, v in raw.items() if k in allowed})
        spec.validate()
        return spec

    def validate(self) -> None:
        """Validate finite values, supported combinations, and allocation bounds."""
        numeric_fields = (
            "width_mm", "height_mm", "radius_mm", "arc_angle_deg",
            "min_thickness_mm", "max_thickness_mm", "layer_height_mm",
            "pitch_mm", "optical_gamma", "exposure_ev", "black_point",
            "white_point", "tone_gamma", "psf_sigma_mm", "border_width_mm",
            "frame_thickness_mm", "color_layer_thickness_mm",
            "white_base_thickness_mm", "mouse_ear_diameter_mm",
            "mouse_ear_thickness_mm",
            "brim_width_mm", "nozzle_diameter_mm",
        )
        for name in numeric_fields:
            value = getattr(self, name)
            if isinstance(value, bool) or not isinstance(value, (int, float)):
                raise TypeError(f"{name} must be a number")
            if not math.isfinite(float(value)):
                raise ValueError(f"{name} must be finite")

        for name in ("enable_deconvolution", "enable_dithering", "add_mouse_ears", "mirror_horizontal"):
            if not isinstance(getattr(self, name), bool):
                raise TypeError(f"{name} must be true or false")
        if type(self.rotation_deg) is not int or self.rotation_deg not in (0, 90, 180, 270):
            raise ValueError("rotation_deg must be 0, 90, 180, or 270 clockwise")
        if not isinstance(self.buttress.enabled, bool):
            raise TypeError("buttress.enabled must be true or false")
        for name in ("taper_angle_deg", "min_aspect_ratio", "thickness_mm", "depth_ratio"):
            value = getattr(self.buttress, name)
            if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(float(value)):
                raise ValueError(f"buttress.{name} must be a finite number")

        if self.spec_version != 2:
            raise ValueError(f"Unsupported spec_version {self.spec_version}; expected 2")
        if self.adaptive_max_thickness_error_mm is not None:
            tolerance = self.adaptive_max_thickness_error_mm
            if isinstance(tolerance, bool) or not isinstance(tolerance, (int, float)) or not math.isfinite(tolerance) or not 0.005 <= tolerance <= 0.1:
                raise ValueError("adaptive_max_thickness_error_mm must be 0.005–0.1 mm or null")
        from .print_handoff import validate_print_settings
        validate_print_settings(self.printer_volume_mm, self.brim_width_mm)
        if not 0.2 <= self.nozzle_diameter_mm <= 1.2:
            raise ValueError("nozzle_diameter_mm must be between 0.2 and 1.2 mm")
        if self.calibration_profile is not None:
            from .calibration import validate_calibration_profile
            validate_calibration_profile(self.calibration_profile)
            measured = self.calibration_profile["measured_thickness_mm"]
            if self.min_thickness_mm < measured[0] or self.max_thickness_mm > measured[-1]:
                raise ValueError("Selected thickness range exceeds the measured calibration range")
            process = self.calibration_profile["process"]
            if abs(float(process["layer_height_mm"]) - self.layer_height_mm) > 1e-6:
                raise ValueError("Calibration layer height differs from the selected print process")
            if abs(float(process["nozzle_mm"]) - self.nozzle_diameter_mm) > 1e-6:
                raise ValueError("Calibration nozzle differs from the selected print process")
        if not isinstance(self.algorithm_version, str) or not self.algorithm_version.strip():
            raise ValueError("algorithm_version must be a non-empty string")
        if self.photo_treatment not in {"neutral", "portrait", "landscape", "low_light", "line_art", "custom"}:
            raise ValueError("Unsupported photo_treatment")
        if self.preset_id is not None and not isinstance(self.preset_id, str):
            raise TypeError("preset_id must be a string or null")
        if self.preset_version is not None and (
            not isinstance(self.preset_version, int) or isinstance(self.preset_version, bool)
        ):
            raise TypeError("preset_version must be an integer or null")
        if not isinstance(self.rl_iterations, int) or isinstance(self.rl_iterations, bool):
            raise TypeError("rl_iterations must be an integer")
        if not (0 <= self.rl_iterations <= 30):
            raise ValueError("rl_iterations must be in range [0, 30]")
        if not (10.0 <= self.width_mm <= 250.0) or not (10.0 <= self.height_mm <= 250.0):
            raise ValueError("width_mm and height_mm must each be in range [10, 250]")
        if self.width_mm <= 0 or self.height_mm <= 0:
            raise ValueError(f"Width ({self.width_mm}) and height ({self.height_mm}) must be positive")
        if self.min_thickness_mm < 0.4:
            raise ValueError(f"min_thickness_mm ({self.min_thickness_mm}) below minimum printable skin (0.4mm)")
        if self.max_thickness_mm <= self.min_thickness_mm:
            raise ValueError(f"max_thickness_mm ({self.max_thickness_mm}) must exceed min_thickness_mm ({self.min_thickness_mm})")
        if not (0.02 <= self.layer_height_mm <= 0.30):
            raise ValueError(f"layer_height_mm ({self.layer_height_mm}) must be in range [0.02, 0.30] mm")
        if not (0.08 <= self.pitch_mm <= 2.0):
            raise ValueError(f"pitch_mm ({self.pitch_mm}) must be in range [0.08, 2.0] mm")
        if not (0.1 <= self.optical_gamma <= 5.0):
            raise ValueError("optical_gamma must be in range [0.1, 5.0]")
        if not (-3.0 <= self.exposure_ev <= 3.0):
            raise ValueError("exposure_ev must be in range [-3, 3]")
        if not (0.0 <= self.black_point < self.white_point <= 1.0) or self.white_point - self.black_point < 0.01:
            raise ValueError("black_point and white_point must define at least 0.01 of tonal range")
        if not (0.25 <= self.tone_gamma <= 4.0):
            raise ValueError("tone_gamma must be in range [0.25, 4]")
        if not (0.0 <= self.psf_sigma_mm <= 3.0):
            raise ValueError("psf_sigma_mm must be in range [0, 3.0] mm")
        if self.border_width_mm < 0.0 or self.border_width_mm > 20.0:
            raise ValueError("border_width_mm must be in range [0, 20] mm")
        if self.frame_thickness_mm < self.min_thickness_mm:
            raise ValueError("frame_thickness_mm must be at least min_thickness_mm")
        if self.mount_type == MountType.NONE and self.border_width_mm != 0.0:
            raise ValueError("border_width_mm must be 0 when mount_type is 'none'")
        if self.mount_type not in (MountType.NONE, MountType.FRAME_BORDER):
            raise ValueError(
                f"mount_type '{self.mount_type.value}' is not geometry-verified; "
                "use 'frame_border' or 'none'"
            )
        if self.lamp_adapter_id is not None:
            if self.lamp_adapter_id != "philips_joyvision_27_32_v1":
                raise ValueError("Unknown lamp_adapter_id; use 'philips_joyvision_27_32_v1' or null")
            # This version deliberately releases one panel envelope. The fitted
            # collar must never be scaled to accommodate another panel or lamp.
            supported = (
                self.shape == ShapeType.CURVED_ARC
                and ((self.width_mm == 90.0 and self.height_mm == 120.0) or (self.width_mm == 120.0 and self.height_mm == 80.0))
                and self.arc_angle_deg == 120.0
                and self.mount_type == MountType.FRAME_BORDER
                and self.border_width_mm == 3.0 and self.frame_thickness_mm == 3.0
                and self.max_thickness_mm <= 3.0
                and self.pitch_mm in (0.25, 0.35)
                and self.color_mode == ColorMode.MONOCHROME
                and not self.buttress.enabled and not self.add_mouse_ears
            )
            if not supported:
                raise ValueError(
                    "Philips JoyVision adapter v1 requires a 90 x 120 mm portrait or 120 x 80 mm landscape monochrome panel, "
                    "120 degree curved arc, 3 mm external frame and frame thickness, "
                    "maximum relief thickness <= 3 mm, 0.25 or 0.35 mm sampling, "
                    "and no modeled fins or mouse ears"
                )
        if self.aspect_mode not in (AspectMode.PRESERVE, AspectMode.CROP):
            raise ValueError("aspect_mode must be 'preserve' or 'crop' for spec_version 2")
        if self.shape == ShapeType.CURVED_ARC:
            if self.radius_mm <= 0:
                raise ValueError(f"radius_mm ({self.radius_mm}) must be positive for curved arc")
            if not (10.0 <= self.arc_angle_deg <= 180.0):
                raise ValueError(f"arc_angle_deg ({self.arc_angle_deg}) must be in [10, 180] degrees")
        if self.shape in (ShapeType.CYLINDER, ShapeType.GLOBE) and self.radius_mm <= 0:
            raise ValueError(f"radius_mm ({self.radius_mm}) must be positive for {self.shape.value}")
        if self.shape == ShapeType.CIRCULAR_FLAT and (self.width_mm != self.height_mm or self.mount_type != MountType.NONE):
            raise ValueError("Circular flat panels require equal width and height, and no rectangular frame")

        estimate = self.estimate_panel_resources()
        if estimate["mesh_points"] > 4_000_000:
            raise ValueError(
                f"Requested sampling grid ({estimate['mesh_rows']}x{estimate['mesh_cols']}) "
                "exceeds the 4,000,000 point limit; "
                "increase pitch_mm or reduce image size"
            )
