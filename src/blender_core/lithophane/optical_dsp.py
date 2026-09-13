"""Optical DSP pipeline: turbid media deconvolution, Beer-Lambert mapping, and error diffusion."""

from __future__ import annotations

import math
from pathlib import Path
from typing import Optional, Tuple, Union

import numpy as np

try:
    from PIL import Image
except ImportError:
    Image = None

try:
    from scipy.signal import fftconvolve
except ImportError:
    # Fallback to simple numpy convolution if scipy is unavailable
    fftconvolve = None

from .filament_db import get_filament_profile
from .spec import FilamentProfile, LithophaneSpec


def load_and_resample_image(
    image_path: Union[str, Path],
    target_width_mm: float,
    target_height_mm: float,
    pitch_mm: float,
) -> Tuple[np.ndarray, np.ndarray]:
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

    with Image.open(path) as img:
        img = img.convert("RGBA")
        # Composite onto solid white background
        background = Image.new("RGBA", img.size, (255, 255, 255, 255))
        composite = Image.alpha_composite(background, img).convert("RGB")

        cols = max(2, int(round(target_width_mm / pitch_mm)))
        rows = max(2, int(round(target_height_mm / pitch_mm)))

        # Use high-quality antialiased Lanczos resampling
        resampled = composite.resize((cols, rows), Image.Resampling.LANCZOS)
        rgb = np.asarray(resampled, dtype=np.float32) / 255.0

    # Rec. 709 linear perceptual luminance
    luminance = (
        0.2126 * rgb[:, :, 0] +
        0.7152 * rgb[:, :, 1] +
        0.0722 * rgb[:, :, 2]
    ).astype(np.float32)

    luminance = np.clip(luminance, 0.0, 1.0)
    return rgb, luminance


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
            return fftconvolve(data, kernel, mode="same")
        # Fallback padding and 2d convolve using numpy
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
) -> Tuple[np.ndarray, np.ndarray]:
    """
    Executes full optical DSP pipeline from source image to continuous/dithered thickness grid.

    Returns:
        thickness_grid: (H, W) float32 array in mm
        rgb_grid: (H, W, 3) float32 array in [0, 1]
    """
    if filament is None:
        filament = get_filament_profile(spec.filament_id)

    rgb, luminance = load_and_resample_image(
        image_path=image_path,
        target_width_mm=spec.width_mm,
        target_height_mm=spec.height_mm,
        pitch_mm=spec.pitch_mm,
    )

    processed_lum = luminance
    if spec.enable_deconvolution:
        sigma_px = max(0.5, spec.psf_sigma_mm / spec.pitch_mm)
        processed_lum = richardson_lucy_deconvolution(
            image=processed_lum,
            psf_sigma_px=sigma_px,
            iterations=spec.rl_iterations,
        )

    thickness = apply_beer_lambert_mapping(
        luminance=processed_lum,
        mu=filament.extinction_coeff_mu,
        t_min=spec.min_thickness_mm,
        t_max=spec.max_thickness_mm,
        gamma=spec.optical_gamma,
    )

    if spec.enable_dithering:
        thickness = apply_thickness_error_diffusion(
            continuous_thickness=thickness,
            layer_height=spec.layer_height_mm,
            min_thickness=spec.min_thickness_mm,
            max_thickness=spec.max_thickness_mm,
        )

    return thickness, rgb
