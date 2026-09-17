import numpy as np
from typing import Dict, Any, Optional, Tuple
from PIL import Image
from scipy.ndimage import binary_erosion, distance_transform_edt

def load_binary_mask(png_path: str, threshold: int = 128, isolate_shadows: bool = False) -> np.ndarray:
    """Load an image (RGBA or grayscale) and convert to a boolean mask."""
    if isolate_shadows:
        from blender_core.reconstruction.perception.board_extractor import extract_foreground_mask_isolating_shadows
        return extract_foreground_mask_isolating_shadows(png_path)

    img = Image.open(png_path)
    if img.mode == "RGBA":
        alpha = np.array(img.split()[-1])
        return alpha > threshold
    else:
        gray = np.array(img.convert("L"))
        return gray > threshold

def calculate_silhouette_iou(mask_ref: np.ndarray, mask_cand: np.ndarray) -> float:
    """
    Calculate the Intersection over Union (IoU) between two binary masks.
    Returns 0.0 if either mask is empty or non-overlapping.
    """
    if mask_ref.shape != mask_cand.shape:
        raise ValueError(
            f"Shape mismatch: reference {mask_ref.shape} vs candidate {mask_cand.shape}"
        )
    
    intersection = np.logical_and(mask_ref, mask_cand)
    union = np.logical_or(mask_ref, mask_cand)
    
    union_count = np.sum(union)
    if union_count == 0:
        return 0.0
    
    inter_count = np.sum(intersection)
    return float(inter_count / union_count)

def extract_boundary(mask: np.ndarray) -> np.ndarray:
    """
    Extract the 1-pixel boundary contour of a binary mask using binary erosion.
    Boundary = Mask AND NOT(ErodedMask).
    """
    if not np.any(mask):
        return np.zeros_like(mask, dtype=bool)
    structure = np.array([[0, 1, 0], [1, 1, 1], [0, 1, 0]], dtype=bool)
    eroded = binary_erosion(mask, structure=structure)
    return np.logical_and(mask, np.logical_not(eroded))

def calculate_symmetric_boundary_distance(
    mask_ref: np.ndarray,
    mask_cand: np.ndarray,
    pixel_size_mm: Optional[float] = None
) -> Dict[str, Any]:
    """
    Calculate the symmetric mean boundary distance between reference and candidate contours.
    d_sym = 0.5 * (mean(dist(B_ref -> B_cand)) + mean(dist(B_cand -> B_ref)))
    Reports both pixel displacement and calibrated physical distance in mm.
    """
    if mask_ref.shape != mask_cand.shape:
        raise ValueError(f"Shape mismatch: {mask_ref.shape} vs {mask_cand.shape}")

    b_ref = extract_boundary(mask_ref)
    b_cand = extract_boundary(mask_cand)

    ref_empty = not np.any(b_ref)
    cand_empty = not np.any(b_cand)

    if ref_empty or cand_empty:
        return {
            "valid": False,
            "symmetric_mean_px": None,
            "symmetric_mean_mm": None,
            "ref_to_cand_px": None,
            "cand_to_ref_px": None,
            "error": "Empty boundary detected in reference or candidate mask."
        }

    # Exact Euclidean Distance Transforms
    dt_ref = distance_transform_edt(~b_ref)
    dt_cand = distance_transform_edt(~b_cand)

    # Directed distances
    d_ref_to_cand = float(np.mean(dt_cand[b_ref]))
    d_cand_to_ref = float(np.mean(dt_ref[b_cand]))
    sym_mean_px = 0.5 * (d_ref_to_cand + d_cand_to_ref)

    result = {
        "valid": True,
        "symmetric_mean_px": round(sym_mean_px, 3),
        "ref_to_cand_px": round(d_ref_to_cand, 3),
        "cand_to_ref_px": round(d_cand_to_ref, 3),
        "pixel_size_mm": round(pixel_size_mm, 5) if pixel_size_mm else None
    }

    if pixel_size_mm is not None:
        result["symmetric_mean_mm"] = round(sym_mean_px * pixel_size_mm, 3)
        result["ref_to_cand_mm"] = round(d_ref_to_cand * pixel_size_mm, 3)
        result["cand_to_ref_mm"] = round(d_cand_to_ref * pixel_size_mm, 3)
    else:
        result["symmetric_mean_mm"] = None

    return result

def evaluate_view_discrepancy(
    ref_mask_path: str,
    cand_mask_path: str,
    ortho_scale_mm: float,
    resolution: int,
    isolate_shadows: bool = False
) -> Dict[str, Any]:
    """
    Comprehensive evaluation of a single view comparing reference and candidate masks.
    Computes both Silhouette IoU and Symmetric Boundary Distance.
    """
    mask_ref = load_binary_mask(ref_mask_path, isolate_shadows=isolate_shadows)
    mask_cand = load_binary_mask(cand_mask_path)

    pixel_size_mm = ortho_scale_mm / float(resolution)

    iou = calculate_silhouette_iou(mask_ref, mask_cand)
    boundary_stats = calculate_symmetric_boundary_distance(mask_ref, mask_cand, pixel_size_mm)

    return {
        "silhouette_iou": round(iou, 4),
        "boundary_distance": boundary_stats,
        "ref_foreground_pixels": int(np.sum(mask_ref)),
        "cand_foreground_pixels": int(np.sum(mask_cand)),
        "resolution": resolution,
        "pixel_size_mm": round(pixel_size_mm, 5)
    }
