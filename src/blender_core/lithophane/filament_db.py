"""Empirical filament characterization database and repository."""

from __future__ import annotations

from typing import Dict, List, Optional
from .spec import FilamentProfile


_FILAMENT_CATALOG: Dict[str, FilamentProfile] = {
    "generic_lithophane_pla_white": FilamentProfile(
        filament_id="generic_lithophane_pla_white",
        name="Generic Lithophane White PLA (Uncalibrated Starter)",
        ior=1.46,
        extinction_coeff_mu=1.30,
        scattering_albedo=0.80,
        recommended_t_min=0.80,
        recommended_t_max=3.00,
        recommended_layer_height=0.08,
        color_hex="#F7F7F2",
        calibration_status="uncalibrated_estimate",
        provenance="Generic white lithophane PLA starting estimate; not measured from the user's spool",
    ),
    "bambu_pla_basic_white": FilamentProfile(
        filament_id="bambu_pla_basic_white",
        name="Bambu Lab PLA Basic Jade White",
        ior=1.46,
        extinction_coeff_mu=1.38,
        scattering_albedo=0.82,
        recommended_t_min=0.72,
        recommended_t_max=2.64,
        recommended_layer_height=0.08,
        color_hex="#F8FAFC",
    ),
    "bambu_cmyk_cyan": FilamentProfile(
        filament_id="bambu_cmyk_cyan",
        name="Bambu Lab PLA CMYK Cyan",
        ior=1.48,
        extinction_coeff_mu=2.45,
        scattering_albedo=0.65,
        recommended_t_min=0.24,
        recommended_t_max=0.64,
        recommended_layer_height=0.08,
        color_hex="#00A3E0",
    ),
    "bambu_cmyk_magenta": FilamentProfile(
        filament_id="bambu_cmyk_magenta",
        name="Bambu Lab PLA CMYK Magenta",
        ior=1.48,
        extinction_coeff_mu=2.30,
        scattering_albedo=0.68,
        recommended_t_min=0.24,
        recommended_t_max=0.64,
        recommended_layer_height=0.08,
        color_hex="#EC008C",
    ),
    "bambu_cmyk_yellow": FilamentProfile(
        filament_id="bambu_cmyk_yellow",
        name="Bambu Lab PLA CMYK Yellow",
        ior=1.47,
        extinction_coeff_mu=1.95,
        scattering_albedo=0.75,
        recommended_t_min=0.24,
        recommended_t_max=0.64,
        recommended_layer_height=0.08,
        color_hex="#FFEF00",
    ),
    "bambu_cmyk_white": FilamentProfile(
        filament_id="bambu_cmyk_white",
        name="Bambu Lab PLA CMYK White Diffuser",
        ior=1.46,
        extinction_coeff_mu=1.42,
        scattering_albedo=0.84,
        recommended_t_min=0.80,
        recommended_t_max=2.80,
        recommended_layer_height=0.08,
        color_hex="#FFFFFF",
    ),
    "generic_pla_white": FilamentProfile(
        filament_id="generic_pla_white",
        name="Generic Standard White PLA",
        ior=1.46,
        extinction_coeff_mu=1.30,
        scattering_albedo=0.80,
        recommended_t_min=0.80,
        recommended_t_max=3.00,
        recommended_layer_height=0.08,
        color_hex="#F1F5F9",
    ),
    "polymaker_pla_warm_white": FilamentProfile(
        filament_id="polymaker_pla_warm_white",
        name="Polymaker PolyLite Warm White PLA",
        ior=1.46,
        extinction_coeff_mu=1.35,
        scattering_albedo=0.81,
        recommended_t_min=0.72,
        recommended_t_max=2.80,
        recommended_layer_height=0.08,
        color_hex="#FFFDF0",
    ),
    "bambu_petg_translucent": FilamentProfile(
        filament_id="bambu_petg_translucent",
        name="Bambu Lab PETG Translucent Clear/White",
        ior=1.57,
        extinction_coeff_mu=0.92,
        scattering_albedo=0.60,
        recommended_t_min=1.00,
        recommended_t_max=3.60,
        recommended_layer_height=0.12,
        color_hex="#E2E8F0",
    ),
}


def get_filament_profile(filament_id: str, *, strict: bool = False) -> FilamentProfile:
    """Retrieve a profile; strict callers never receive a silent substitution."""
    if filament_id in _FILAMENT_CATALOG:
        return _FILAMENT_CATALOG[filament_id]
    if strict:
        raise ValueError(f"Unknown filament profile '{filament_id}'")
    return _FILAMENT_CATALOG["generic_lithophane_pla_white"]


def list_filament_profiles() -> List[FilamentProfile]:
    """Return list of all registered filament profiles."""
    return list(_FILAMENT_CATALOG.values())


def register_filament_profile(profile: FilamentProfile) -> None:
    """Register or override a filament profile."""
    _FILAMENT_CATALOG[profile.filament_id] = profile
