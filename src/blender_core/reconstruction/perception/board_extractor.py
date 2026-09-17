import os
import re
import shutil
import subprocess
from typing import Dict, Any, List, Optional, Tuple
from PIL import Image, ImageDraw, ImageFont
import numpy as np

from blender_core.reconstruction.models.evidence import PanelIdentity, EvidenceLedger

# Pinned OCR Engine Specification
TESSERACT_BIN = "/opt/homebrew/bin/tesseract"
TESSERACT_VERSION_EXPECTED = "5.5.2"

class CalloutContract:
    """
    Explicit specification and product contract for drawing sheet callouts.
    Defines the supported vocabulary, units, placement rules, and confidence thresholds.
    """
    SUPPORTED_KEYS = {
        "WIDTH": "overall_width",
        "W": "overall_width",
        "HEIGHT": "overall_height",
        "H": "overall_height",
        "LENGTH": "overall_length",
        "L": "overall_length",
        "BASE_W": "base_width",
        "BASE_L": "base_length",
        "TOP_W": "top_width",
        "TOP_L": "top_length",
        "MID_W": "mid_width",
        "MID_L": "mid_length"
    }
    SUPPORTED_UNITS = {"mm", "millimetres", "millimeters"}
    MIN_CONFIDENCE_THRESHOLD = 70.0 # Tokens below 70% confidence are never locked as authoritative
    PROXIMITY_MARGIN_PX = 150 # Max pixel distance to geometrically associate callout with panel

class PerceptionError(Exception):
    """Base exception for perception failures."""
    pass

class OCRDependencyMissing(PerceptionError):
    """Raised when Tesseract OCR binary is not found."""
    pass

class PerceptionConflictError(PerceptionError):
    """Raised when visual or textual evidence on the drawing contains contradictions."""
    pass

class UnsupportedVisualFeatureDetected(PerceptionError):
    """Raised when drawing contains visual annotations indicating unsupported geometry (e.g. clips)."""
    pass

def check_tesseract_available() -> Tuple[bool, str]:
    """Check if Tesseract binary is available and report version."""
    if not os.path.exists(TESSERACT_BIN):
        tess_path = shutil.which("tesseract")
        if not tess_path:
            return False, "Tesseract executable not found on system."
        bin_to_use = tess_path
    else:
        bin_to_use = TESSERACT_BIN

    try:
        res = subprocess.run([bin_to_use, "--version"], capture_output=True, text=True, check=True)
        first_line = res.stdout.splitlines()[0] if res.stdout else ""
        return True, first_line
    except Exception as e:
        return False, f"Failed to execute tesseract: {e}"

def create_concept_drawing_board(
    panel_images: Dict[str, str], # "front", "top", "right" -> path
    output_path: str,
    layout: Optional[Dict[str, Tuple[int, int, int, int]]] = None,
    dimension_callouts: Optional[List[Dict[str, Any]]] = None,
    annotations: Optional[List[Dict[str, Any]]] = None,
    title: str = "DWG: DESK ORGANIZER CONTAINER"
) -> Dict[str, Tuple[int, int, int, int]]:
    """
    Synthesize an engineering drawing sheet with neutral layout, borders, view titles, and callouts.
    Ensures callouts are rendered with high-contrast, scalable text suitable for OCR.
    """
    board_w = 1600
    board_h = 1100
    sheet = Image.new("RGB", (board_w, board_h), color=(248, 248, 250))
    draw = ImageDraw.Draw(sheet)

    # Drawing sheet borders
    draw.rectangle([20, 20, board_w - 20, board_h - 20], outline=(50, 50, 60), width=3)
    draw.rectangle([25, 25, board_w - 25, board_h - 25], outline=(170, 170, 180), width=1)

    # Title block
    draw.rectangle([board_w - 500, board_h - 130, board_w - 25, board_h - 25], outline=(50, 50, 60), width=2)
    draw.text((board_w - 480, board_h - 115), title, fill=(20, 20, 30))
    draw.text((board_w - 480, board_h - 85), "PROJECTION: THIRD ANGLE (ORTHOGRAPHIC)", fill=(70, 70, 80))
    draw.text((board_w - 480, board_h - 55), "UNITS: MILLIMETRES (mm)", fill=(70, 70, 80))

    # Font setup
    font = None
    for font_path in ["/System/Library/Fonts/Helvetica.ttc", "/System/Library/Fonts/SFNSMono.ttf"]:
        if os.path.exists(font_path):
            try:
                font = ImageFont.truetype(font_path, 22)
                break
            except Exception:
                pass
    if font is None:
        font = ImageFont.load_default()

    # Default layout if not provided (Standard 3rd angle: Top top-left, Front bottom-left, Right bottom-right)
    if layout is None:
        layout = {
            "top": (80, 70, 480, 480),
            "front": (80, 560, 480, 480),
            "right": (640, 560, 480, 480)
        }

    panel_crops = {}
    for view, (px, py, pw, ph) in layout.items():
        if view in panel_images and os.path.exists(panel_images[view]):
            view_img = Image.open(panel_images[view]).resize((pw, ph), Image.Resampling.LANCZOS)
            sheet.paste(view_img, (px, py))
            draw.rectangle([px, py, px + pw, py + ph], outline=(140, 140, 150), width=1)
            # Distinct view header text
            draw.text((px + 15, py + 15), f"VIEW: {view.upper()}", fill=(30, 30, 40), font=font)
            panel_crops[view] = (px, py, pw, ph)

    # Render dimension callouts
    if dimension_callouts:
        for callout in dimension_callouts:
            text = callout.get("text", "")
            pos = callout.get("pos", (100, 100))
            color = callout.get("color", (180, 20, 20))
            line_pts = callout.get("line", None)
            if line_pts:
                draw.line(line_pts, fill=color, width=2)
            draw.text(pos, text, fill=color, font=font)

    # Additional text annotations (e.g. notes or feature tags)
    if annotations:
        for ann in annotations:
            text = ann.get("text", "")
            pos = ann.get("pos", (200, 200))
            color = ann.get("color", (40, 40, 50))
            draw.text(pos, text, fill=color, font=font)

    os.makedirs(os.path.dirname(output_path), exist_ok=True)
    sheet.save(output_path)
    return panel_crops

def parse_drawing_sheet_with_ocr(
    board_path: str,
    panel_regions: Optional[Dict[str, Tuple[int, int, int, int]]] = None
) -> Dict[str, Any]:
    """
    Parse drawing sheet using Tesseract OCR:
    - Preprocesses drawing sheet to high-contrast binary for robust token extraction.
    - Extracts word tokens with geometric bounding boxes and confidence scores.
    - Identifies view labels (VIEW: FRONT, etc.) and associates panel identities.
    - Extracts dimension callouts adhering to CalloutContract.
    - Geometrically associates callouts to nearest panels.
    - Flags low-confidence tokens (confidence < 70%).
    - Detects unsupported feature annotations (e.g. SNAP_FIT).
    - Detects conflicting callouts.
    """
    avail, ver = check_tesseract_available()
    if not avail:
        raise OCRDependencyMissing(f"Tesseract OCR is required for image parsing: {ver}")

    bin_path = TESSERACT_BIN if os.path.exists(TESSERACT_BIN) else shutil.which("tesseract")

    # Preprocess image to high-contrast black & white for optimal OCR accuracy
    img = Image.open(board_path).convert("L")
    bw_img = img.point(lambda x: 0 if x < 185 else 255)
    temp_bw_path = board_path + ".ocr_preproc.png"
    bw_img.save(temp_bw_path)

    try:
        cmd = [bin_path, temp_bw_path, "stdout", "--psm", "11", "tsv"]
        res = subprocess.run(cmd, capture_output=True, text=True)
        if res.returncode != 0:
            raise PerceptionError(f"Tesseract OCR failed on {board_path}: {res.stderr}")
    finally:
        if os.path.exists(temp_bw_path):
            try:
                os.remove(temp_bw_path)
            except OSError:
                pass

    lines = res.stdout.strip().splitlines()
    if not lines or len(lines) <= 1:
        raise PerceptionError("OCR produced no tokens from drawing image.")

    tokens = []
    # TSV headers: level, page_num, block_num, par_num, line_num, word_num, left, top, width, height, conf, text
    for line in lines[1:]:
        parts = line.split("\t")
        if len(parts) >= 12 and parts[0] == "5":
            try:
                conf = float(parts[10])
                text = parts[11].strip()
                if not text:
                    continue
                left = int(parts[6])
                top = int(parts[7])
                width = int(parts[8])
                height = int(parts[9])
                tokens.append({
                    "text": text,
                    "conf": conf,
                    "box": (left, top, width, height),
                    "center": (left + width / 2.0, top + height / 2.0)
                })
            except ValueError:
                continue

    # 1. Full text string reconstruction for regex matching
    full_text_str = " ".join(t["text"] for t in tokens)

    # 2. Check for unsupported visual features in drawing text
    unsupported_detected = []
    for pat in [r"SNAP[_\s-]?FIT", r"HINGE", r"LATCH", r"CLIP"]:
        if re.search(pat, full_text_str, re.IGNORECASE):
            unsupported_detected.append(pat)
    if unsupported_detected:
        raise UnsupportedVisualFeatureDetected(
            f"Drawing contains visual annotations for unsupported features: {unsupported_detected}. "
            f"System declines reconstruction at perception layer."
        )

    # 3. Detect view headers and map panels
    detected_views = {}
    for i, tok in enumerate(tokens):
        if tok["text"].upper() in ["VIEW:", "VIEW"] and i + 1 < len(tokens):
            next_tok = tokens[i + 1]
            view_candidate = next_tok["text"].upper().replace(":", "")
            if view_candidate in ["FRONT", "TOP", "RIGHT"]:
                detected_views[view_candidate.lower()] = {
                    "header_box": tok["box"],
                    "header_center": tok["center"]
                }

    # 4. Extract dimension callouts
    # Match patterns like "WIDTH: 75.0 mm", "HEIGHT: 45.0 mm", "TOP_W: 70.0 mm"
    callouts = []
    i = 0
    while i < len(tokens):
        tok = tokens[i]
        clean_text = tok["text"].upper().rstrip(":")
        matched_key = None
        for key in CalloutContract.SUPPORTED_KEYS.keys():
            if clean_text == key:
                matched_key = key
                break

        if matched_key and i + 1 < len(tokens):
            val_tok = tokens[i + 1]
            val_match = re.search(r"([0-9]+\.?[0-9]*)", val_tok["text"])
            if val_match:
                val = float(val_match.group(1))
                unit = "mm"
                avg_conf = (tok["conf"] + val_tok["conf"]) / 2.0
                center = ((tok["box"][0] + val_tok["box"][0] + val_tok["box"][2]) / 2.0,
                          (tok["box"][1] + val_tok["box"][1] + val_tok["box"][3]) / 2.0)

                callouts.append({
                    "key": matched_key,
                    "target_param": CalloutContract.SUPPORTED_KEYS[matched_key],
                    "raw_text": f"{tok['text']} {val_tok['text']}",
                    "value": val,
                    "unit": unit,
                    "confidence": avg_conf,
                    "center": center,
                    "tokens": [tok, val_tok]
                })
                i += 2
                continue
        i += 1

    # 5. Check for conflicting callouts
    seen_params = {}
    conflicts = []
    for c in callouts:
        p_name = c["target_param"]
        val = c["value"]
        if p_name in seen_params:
            if abs(seen_params[p_name]["value"] - val) > 0.1: # Numerical disagreement
                conflicts.append({
                    "param": p_name,
                    "val1": seen_params[p_name]["value"],
                    "val2": val,
                    "pos1": seen_params[p_name]["center"],
                    "pos2": c["center"]
                })
        else:
            seen_params[p_name] = c

    if conflicts:
        raise PerceptionConflictError(
            f"Perception detected conflicting dimension callouts on drawing sheet: {conflicts}. "
            f"Halting before specification generation."
        )

    # 6. Geometric association of callouts to panels
    effective_panels = panel_regions or {}
    associated_callouts = {}
    for c in callouts:
        best_view = None
        min_dist = float("inf")
        for view_name, rect in effective_panels.items():
            rx, ry, rw, rh = rect
            p_center = (rx + rw / 2.0, ry + rh / 2.0)
            dist = np.hypot(c["center"][0] - p_center[0], c["center"][1] - p_center[1])
            if dist < min_dist:
                min_dist = dist
                best_view = view_name

        c["associated_panel"] = best_view
        c["distance_to_panel_px"] = round(min_dist, 1)

        # Classification based on confidence
        if c["confidence"] >= CalloutContract.MIN_CONFIDENCE_THRESHOLD:
            c["classification"] = "measured"
            c["is_authoritative"] = True
        else:
            c["classification"] = "inferred"
            c["is_authoritative"] = False
            c["warning"] = f"Low OCR confidence ({c['confidence']:.1f}% < {CalloutContract.MIN_CONFIDENCE_THRESHOLD}%); downgraded to inferred"

        p_id = c["target_param"]
        associated_callouts[p_id] = c

    return {
        "engine": f"tesseract_{ver}",
        "drawing_path": board_path,
        "token_count": len(tokens),
        "detected_views": detected_views,
        "extracted_callouts": associated_callouts,
        "unsupported_features": []
    }

def cross_check_callout_against_pixels(
    panel_crop_path: str,
    callout_value: float,
    dimension_axis: str, # "width" or "height"
    camera_scale: float = 120.0,
    tolerance_pct: Optional[float] = None,
    is_clean_drawing: bool = True
) -> Dict[str, Any]:
    """
    Cross-check extracted OCR / LLM callout dimension against the panel silhouette extent in pixels.
    Enforces a tiered tolerance:
    - 5.0% for clean, scale 1:1 drawings (default)
    - 10.0% for drawings with higher contour noise or clutter
    Handles RGBA masks and RGB images properly.
    """
    if tolerance_pct is None:
        tolerance_pct = 0.05 if is_clean_drawing else 0.10

    if not os.path.exists(panel_crop_path):
        raise FileNotFoundError(f"Crop image not found: {panel_crop_path}")

    img = Image.open(panel_crop_path)
    arr = np.array(img)

    if img.mode == "RGBA":
        mask = arr[:, :, 3] > 128
    else:
        gray = np.mean(arr, axis=2) if len(arr.shape) == 3 else arr
        mask = gray < 200

    if not np.any(mask):
        raise PerceptionError("No silhouette material detected in panel crop for cross-check.")

    y_indices, x_indices = np.where(mask)
    bbox_w_px = x_indices.max() - x_indices.min() + 1
    bbox_h_px = y_indices.max() - y_indices.min() + 1

    img_w, img_h = img.size
    px_per_mm = img_w / camera_scale

    if dimension_axis == "width":
        obs_px = bbox_w_px
        expected_px = callout_value * px_per_mm
    elif dimension_axis == "height":
        obs_px = bbox_h_px
        expected_px = callout_value * px_per_mm
    else:
        raise ValueError(f"Unknown dimension_axis: {dimension_axis}")

    discrepancy_pct = abs(obs_px - expected_px) / expected_px
    if discrepancy_pct > tolerance_pct:
        raise PerceptionConflictError(
            f"Perception pixel cross-check failed: Callout value {callout_value} mm ({expected_px:.1f} px) "
            f"disagrees with observed silhouette span {obs_px} px by {discrepancy_pct*100.0:.1f}% (> {tolerance_pct*100.0}%)."
        )

    return {
        "status": "PASS",
        "callout_val_mm": callout_value,
        "expected_px": round(expected_px, 1),
        "observed_px": int(obs_px),
        "discrepancy_pct": round(discrepancy_pct * 100.0, 2),
        "scale_px_per_mm": round(px_per_mm, 3)
    }

def extract_panels_from_board(
    board_path: str,
    panel_crops: Dict[str, Tuple[int, int, int, int]],
    output_dir: str,
    provenance_source: str = "detected_panel_regions"
) -> Dict[str, Dict[str, Any]]:
    """
    Extract individual panels from a reference board, preserving crop-to-original transforms
    and isolating comparison masks without border contamination.
    Records explicit provenance source.
    """
    if not os.path.exists(board_path):
        raise FileNotFoundError(f"Reference board image not found: {board_path}")

    os.makedirs(output_dir, exist_ok=True)
    board = Image.open(board_path)

    extracted_panels = {}
    for view, (x, y, w, h) in panel_crops.items():
        crop_img = board.crop((x, y, x + w, y + h))
        crop_path = os.path.join(output_dir, f"panel_{view}.png")
        crop_img.save(crop_path)

        extracted_panels[view] = {
            "path": crop_path,
            "view_label": view,
            "crop_rect": [x, y, w, h],
            "projection_type": "orthographic",
            "confidence": 0.95,
            "provenance": provenance_source
        }

    return extracted_panels

def compute_scale_invariant_camera_scale(
    cad_max_extent_mm: float,
    reference_max_extent_px: float,
    render_resolution: int = 512
) -> float:
    """
    Compute calibrated camera_scale for scale-invariant reconstruction.
    Aligns coordinate systems so the CAD model's physical extent renders at
    precisely the reference image's observed pixel span.
    """
    if reference_max_extent_px <= 0:
        raise ValueError(f"reference_max_extent_px must be positive, got {reference_max_extent_px}")
    
    camera_scale = cad_max_extent_mm * float(render_resolution) / float(reference_max_extent_px)
    return round(float(camera_scale), 3)

def extract_foreground_mask_isolating_shadows(
    img_path: str,
    background_threshold: int = 245,
    shadow_cutoff_ratio: float = 0.85
) -> np.ndarray:
    """
    Extract product silhouette from shaded concept art, severing cast floor shadows.
    If naive thresholding touches the bottom edge of the frame (indicative of ground shadow leakage),
    falls back to adaptive luminance/gradient contrast segmentation.
    """
    img = Image.open(img_path)
    if img.mode == "RGBA":
        arr = np.array(img)
        alpha = arr[:, :, -1]
        gray = np.array(img.convert("L"))
        raw_mask = np.logical_and(alpha > 128, gray < background_threshold)
    else:
        gray = np.array(img.convert("L"))
        raw_mask = gray < background_threshold

    # Check for bottom-edge leakage (classic sign of ground plane cast shadow)
    bottom_leak = np.any(raw_mask[-5:, :])

    if not bottom_leak:
        return raw_mask

    # Fallback: Isolate solid object from cast shadow
    foreground_pixels = gray[raw_mask]
    if len(foreground_pixels) == 0:
        return raw_mask

    min_lum = float(np.min(foreground_pixels))
    max_lum = float(np.max(foreground_pixels))
    lum_range = max_lum - min_lum

    if lum_range > 20:
        # Separate dark object body from lighter cast shadow
        shadow_thresh = min_lum + shadow_cutoff_ratio * lum_range
        clean_mask = np.logical_and(raw_mask, gray < shadow_thresh)
        if not np.any(clean_mask[-3:, :]):
            return clean_mask
        
        # If still touching bottom, cut off weak shadow in bottom region
        bottom_h = max(5, int(img.height * 0.12))
        clean_mask[-bottom_h:, :] = np.logical_and(
            clean_mask[-bottom_h:, :],
            gray[-bottom_h:, :] < (min_lum + 0.5 * lum_range)
        )
        return clean_mask

    return raw_mask

