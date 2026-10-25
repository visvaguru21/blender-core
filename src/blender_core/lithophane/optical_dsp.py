"""Optical DSP pipeline: turbid media deconvolution, Beer-Lambert mapping, and error diffusion."""

from __future__ import annotations

import math
from pathlib import Path
from typing import Any, Dict, Optional, Tuple, Union

import numpy as np

try:
    from PIL import Image, ImageCms, ImageOps
except ImportError:
    Image = None
    ImageCms = None
    ImageOps = None

try:
    from scipy.signal import fftconvolve
except ImportError:
    # Fallback to simple numpy convolution if scipy is unavailable
    fftconvolve = None

from .filament_db import get_filament_profile
from .calibration import map_luminance_with_calibration
from .spec import AspectMode, FilamentProfile, LithophaneSpec


def load_and_resample_image(
    image_path: Union[str, Path],
    target_width_mm: float,
    target_height_mm: float,
    pitch_mm: float,
    aspect_mode: Union[AspectMode, str] = AspectMode.PRESERVE,
    return_metadata: bool = False,
    *,
    rotation_deg: int = 0,
    mirror_horizontal: bool = False,
) -> Union[Tuple[np.ndarray, np.ndarray], Tuple[np.ndarray, np.ndarray, Dict[str, Any]]]:
    """
    Load image, composite RGBA onto white, resample to physical pixel pitch,
    and compute perceptual Rec.709 luminance.

    Returns:
        rgb_grid: (H, W, 3) float32 array in [0, 1]
        luminance_grid: (H, W) float32 array in [0, 1]
    """
    if Image is None:
        raise ImportError("Pillow (PIL) is required to load and process source images")

    path = Path(image_path).expanduser().resolve()
    if not path.is_file():
        raise FileNotFoundError(f"Image not found: {path}")

    mode = AspectMode(aspect_mode)
    with Image.open(path) as img:
        source_size = img.size
        source_format = img.format or path.suffix.lstrip(".").upper() or "UNKNOWN"
        exif_orientation = int(img.getexif().get(274, 1))
        img = ImageOps.exif_transpose(img)
        oriented_size = img.size

        icc_applied = False
        icc_warning = None
        icc_bytes = img.info.get("icc_profile")
        if icc_bytes and ImageCms is not None:
            try:
                import io
                # Color conversion operates on RGB. Keep transparency separate so
                # an ICC-tagged PNG is composited just like an untagged PNG.
                alpha = img.getchannel("A") if "A" in img.getbands() else None
                source_profile = ImageCms.ImageCmsProfile(io.BytesIO(icc_bytes))
                target_profile = ImageCms.createProfile("sRGB")
                converted = ImageCms.profileToProfile(
                    img.convert("RGB"), source_profile, target_profile, outputMode="RGB"
                )
                if alpha is not None:
                    converted.putalpha(alpha)
                img = converted
                icc_applied = True
            except Exception as exc:
                icc_warning = f"ICC conversion failed; assumed sRGB ({type(exc).__name__})"

        img = img.convert("RGBA")
        # Composite onto solid white background
        background = Image.new("RGBA", img.size, (255, 255, 255, 255))
        composite = Image.alpha_composite(background, img).convert("RGB")
        if rotation_deg not in (0, 90, 180, 270):
            raise ValueError("rotation_deg must be 0, 90, 180, or 270 clockwise")
        if not isinstance(mirror_horizontal, bool):
            raise TypeError("mirror_horizontal must be true or false")
        if rotation_deg:
            composite = composite.rotate(-rotation_deg, expand=True)
        if mirror_horizontal:
            composite = ImageOps.mirror(composite)
        transformed_size = composite.size
        width_scale = target_width_mm / transformed_size[0]
        height_scale = target_height_mm / transformed_size[1]
        image_scale_mm_per_px = max(width_scale, height_scale) if mode == AspectMode.CROP else min(width_scale, height_scale)
        source_pixels_per_mm = 1.0 / image_scale_mm_per_px
        mesh_samples_per_mm = 1.0 / pitch_mm

        cols = max(2, int(math.ceil(target_width_mm / pitch_mm)) + 1)
        rows = max(2, int(math.ceil(target_height_mm / pitch_mm)) + 1)

        if mode == AspectMode.CROP:
            resampled = ImageOps.fit(
                composite, (cols, rows), method=Image.Resampling.LANCZOS, centering=(0.5, 0.5)
            )
        elif mode == AspectMode.PRESERVE:
            contained = ImageOps.contain(composite, (cols, rows), method=Image.Resampling.LANCZOS)
            resampled = Image.new("RGB", (cols, rows), (255, 255, 255))
            offset = ((cols - contained.width) // 2, (rows - contained.height) // 2)
            resampled.paste(contained, offset)
        else:
            resampled = composite.resize((cols, rows), Image.Resampling.LANCZOS)
        rgb = np.asarray(resampled, dtype=np.float32) / 255.0

    # Convert encoded sRGB to linear-light values before Rec. 709 luminance.
    rgb_linear = np.where(
        rgb <= 0.04045,
        rgb / 12.92,
        np.power((rgb + 0.055) / 1.055, 2.4),
    )
    luminance = (
        0.2126 * rgb_linear[:, :, 0] +
        0.7152 * rgb_linear[:, :, 1] +
        0.0722 * rgb_linear[:, :, 2]
    ).astype(np.float32)

    luminance = np.clip(luminance, 0.0, 1.0)
    if not return_metadata:
        return rgb, luminance
    metadata = {
        "source_format": source_format,
        "source_size_px": list(source_size),
        "oriented_size_px": list(oriented_size),
        "transformed_size_px": list(transformed_size),
        "exif_orientation": exif_orientation,
        "rotation_deg": rotation_deg,
        "mirror_horizontal": mirror_horizontal,
        "icc_applied": icc_applied,
        "icc_warning": icc_warning,
        "aspect_mode": mode.value,
        "grid_size_px": [cols, rows],
        "effective_pitch_mm": [
            float(target_width_mm) / max(1, cols - 1),
            float(target_height_mm) / max(1, rows - 1),
        ],
        "source_pixels_per_mm": source_pixels_per_mm,
        "mesh_samples_per_mm": mesh_samples_per_mm,
        "source_upsample_ratio": mesh_samples_per_mm / source_pixels_per_mm,
    }
    return rgb, luminance, metadata


def create_gaussian_psf(sigma_px: float) -> np.ndarray:
    """Generate a normalized 2D Gaussian point spread function."""
    radius = max(1, int(math.ceil(3.0 * sigma_px)))
    size = 2 * radius + 1
    y, x = np.mgrid[-radius:radius + 1, -radius:radius + 1]
    kernel = np.exp(-(x ** 2 + y ** 2) / (2.0 * sigma_px ** 2))
    total = np.sum(kernel)
    if total > 0:
        kernel /= total
    return kernel.astype(np.float32)


def richardson_lucy_deconvolution(
    image: np.ndarray,
    psf_sigma_px: float,
    iterations: int = 8,
) -> np.ndarray:
    """
    Richardson-Lucy iterative deconvolution to pre-compensate for forward scattering blur.
    Sharpens optical high frequencies before thickness conversion.
    """
    if psf_sigma_px <= 0.1 or iterations <= 0:
        return np.clip(image, 0.0, 1.0)

    psf = create_gaussian_psf(psf_sigma_px)
    psf_mirror = np.flip(psf)

    u = np.clip(image.copy().astype(np.float32), 1e-4, 1.0)
    eps = 1e-7

    def _conv(data: np.ndarray, kernel: np.ndarray) -> np.ndarray:
        if fftconvolve is not None:
            kh, kw = kernel.shape
            ph, pw = kh // 2, kw // 2
            padded = np.pad(data, ((ph, ph), (pw, pw)), mode="reflect")
            convolved = fftconvolve(padded, kernel, mode="same")
            return convolved[ph:ph + data.shape[0], pw:pw + data.shape[1]]
        # Fallback uses the same reflection boundary as the SciPy path.
        kh, kw = kernel.shape
        ph, pw = kh // 2, kw // 2
        padded = np.pad(data, ((ph, ph), (pw, pw)), mode="reflect")
        out = np.zeros_like(data)
        for r in range(kh):
            for c in range(kw):
                out += kernel[r, c] * padded[r:r + data.shape[0], c:c + data.shape[1]]
        return out

    for _ in range(iterations):
        reconv = _conv(u, psf)
        ratio = image / (reconv + eps)
        correction = _conv(ratio, psf_mirror)
        u = u * correction
        u = np.clip(u, 0.0, 1.0)

    return np.clip(u, 0.0, 1.0)


def apply_beer_lambert_mapping(
    luminance: np.ndarray,
    mu: float,
    t_min: float,
    t_max: float,
    gamma: float = 2.0,
) -> np.ndarray:
    """
    Convert normalized luminance [0, 1] to physical thickness [t_min, t_max]
    using the Beer-Lambert transmission decay law: T(t) = exp(-mu * t).
    
    Bright pixels (L=1.0) map to thinnest plastic (t_min).
    Dark pixels (L=0.0) map to thickest plastic (t_max).
    """
    mu_eff = max(0.1, float(mu))
    t_min = max(0.4, float(t_min))
    t_max = max(t_min + 0.1, float(t_max))

    # Optical gamma pre-expansion to linearize perceived backlight brightness
    l_gamma = np.power(np.clip(luminance, 0.0, 1.0), gamma)

    # Physical transmission bounds
    t_trans_min = math.exp(-mu_eff * t_max)  # Darkest transmission
    t_trans_max = math.exp(-mu_eff * t_min)  # Brightest transmission

    # Target transmitted intensity
    t_target = t_trans_min + l_gamma * (t_trans_max - t_trans_min)
    t_target = np.clip(t_target, t_trans_min, t_trans_max)

    # Invert Beer-Lambert: t = -1/mu * ln(T)
    thickness = -np.log(t_target) / mu_eff
    return np.clip(thickness, t_min, t_max).astype(np.float32)


def apply_tone_controls(luminance: np.ndarray, spec: LithophaneSpec) -> np.ndarray:
    """Reversible linear-light tone controls; increasing gamma darkens midtones."""
    exposed = np.clip(luminance * (2.0 ** spec.exposure_ev), 0.0, 1.0)
    normalized = np.clip(
        (exposed - spec.black_point) / (spec.white_point - spec.black_point), 0.0, 1.0,
    )
    return np.power(normalized, spec.tone_gamma).astype(np.float32)


def apply_thickness_error_diffusion(
    continuous_thickness: np.ndarray,
    layer_height: float,
    min_thickness: float,
    max_thickness: float,
) -> np.ndarray:
    """
    Discretize continuous thickness into finite layer heights (e.g. 0.08mm)
    using Floyd-Steinberg error diffusion to eliminate contour banding across gradients.
    """
    lh = max(0.01, float(layer_height))
    t_min = float(min_thickness)
    t_max = float(max_thickness)

    rows, cols = continuous_thickness.shape
    dithered = np.clip(continuous_thickness, t_min, t_max).copy().astype(np.float64)

    for y in range(rows):
        for x in range(cols):
            old_val = dithered[y, x]
            quantized = round(old_val / lh) * lh
            quantized = max(t_min, min(t_max, quantized))
            dithered[y, x] = quantized
            err = old_val - quantized

            if x + 1 < cols:
                dithered[y, x + 1] += err * (7.0 / 16.0)
            if y + 1 < rows:
                if x - 1 >= 0:
                    dithered[y + 1, x - 1] += err * (3.0 / 16.0)
                dithered[y + 1, x] += err * (5.0 / 16.0)
                if x + 1 < cols:
                    dithered[y + 1, x + 1] += err * (1.0 / 16.0)

    return np.clip(dithered, t_min, t_max).astype(np.float32)


def process_image_to_thickness(
    image_path: Union[str, Path],
    spec: LithophaneSpec,
    filament: Optional[FilamentProfile] = None,
    return_metadata: bool = False,
    return_luminance: bool = False,
) -> Union[Tuple[np.ndarray, np.ndarray], Tuple[np.ndarray, np.ndarray, Dict[str, Any]]]:
    """
    Executes full optical DSP pipeline from source image to continuous/dithered thickness grid.

    Returns:
        thickness_grid: (H, W) float32 array in mm
        rgb_grid: (H, W, 3) float32 array in [0, 1]
    """
    if filament is None:
        filament = get_filament_profile(spec.filament_id)

    loaded = load_and_resample_image(
        image_path=image_path,
        target_width_mm=spec.width_mm,
        target_height_mm=spec.height_mm,
        pitch_mm=spec.pitch_mm,
        aspect_mode=spec.aspect_mode,
        rotation_deg=spec.rotation_deg,
        mirror_horizontal=spec.mirror_horizontal,
        return_metadata=return_metadata,
    )
    if return_metadata:
        rgb, luminance, metadata = loaded
    else:
        rgb, luminance = loaded

    processed_lum = apply_tone_controls(luminance, spec)
    if spec.enable_deconvolution:
        sigma_px = max(0.5, spec.psf_sigma_mm / spec.pitch_mm)
        processed_lum = richardson_lucy_deconvolution(
            image=processed_lum,
            psf_sigma_px=sigma_px,
            iterations=spec.rl_iterations,
        )

    if spec.calibration_profile is None:
        thickness = apply_beer_lambert_mapping(
            luminance=processed_lum,
            mu=filament.extinction_coeff_mu,
            t_min=spec.min_thickness_mm,
            t_max=spec.max_thickness_mm,
            gamma=spec.optical_gamma,
        )
    else:
        thickness = map_luminance_with_calibration(
            processed_lum, spec.calibration_profile,
            spec.min_thickness_mm, spec.max_thickness_mm, spec.optical_gamma,
        )

    if spec.enable_dithering:
        thickness = apply_thickness_error_diffusion(
            continuous_thickness=thickness,
            layer_height=spec.layer_height_mm,
            min_thickness=spec.min_thickness_mm,
            max_thickness=spec.max_thickness_mm,
        )

    if return_metadata:
        metadata["thickness_range_mm"] = [float(np.min(thickness)), float(np.max(thickness))]
        metadata["filters"] = {
            "deconvolution": bool(spec.enable_deconvolution),
            "dithering": bool(spec.enable_dithering),
        }
        metadata["optical_mapping"] = "measured_lut" if spec.calibration_profile else "generic_beer_lambert"
        metadata["tone_controls"] = {
            "exposure_ev": spec.exposure_ev, "black_point": spec.black_point,
            "white_point": spec.white_point, "tone_gamma": spec.tone_gamma,
        }
        if return_luminance:
            return thickness, rgb, metadata, processed_lum
        return thickness, rgb, metadata
    return thickness, rgb
