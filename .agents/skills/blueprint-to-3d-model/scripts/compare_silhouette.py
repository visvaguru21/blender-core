#!/usr/bin/env python3
"""Compares rendered silhouette image against reference blueprint image (Gate G6, IoU threshold >= 0.90)."""

import argparse
import json
import os
import sys

try:
    import numpy as np
    from PIL import Image
    PIL_NUMPY_AVAILABLE = True
except ImportError:
    PIL_NUMPY_AVAILABLE = False


def compute_silhouette_iou(img1_path, img2_path):
    if not PIL_NUMPY_AVAILABLE:
        return 0.0, "Pillow or numpy not installed"

    try:
        im1 = Image.open(img1_path).convert("L")
        im2 = Image.open(img2_path).convert("L")

        # Resize im2 to match im1
        im2 = im2.resize(im1.size)

        arr1 = np.array(im1) < 128  # Foreground mask (dark pixels or binary mask)
        arr2 = np.array(im2) < 128

        intersection = np.logical_and(arr1, arr2).sum()
        union = np.logical_or(arr1, arr2).sum()

        if union == 0:
            return 1.0, "Empty masks"

        iou = float(intersection) / float(union)
        return iou, "OK"
    except Exception as e:
        return 0.0, str(e)


def main():
    parser = argparse.ArgumentParser(description="Compute silhouette IoU between render image and reference blueprint image (Gate G6).")
    parser.add_argument("render_img", help="Path to rendered silhouette PNG")
    parser.add_argument("reference_img", help="Path to reference blueprint/photo image")
    parser.add_argument("--threshold", type=float, default=0.90, help="Minimum passing IoU threshold (default 0.90)")
    args = parser.parse_args()

    if not PIL_NUMPY_AVAILABLE:
        print("ERROR: Pillow and numpy are required. Install with: pip install Pillow numpy")
        sys.exit(1)

    if not os.path.exists(args.render_img) or not os.path.exists(args.reference_img):
        print(f"ERROR: One or both image files missing: {args.render_img}, {args.reference_img}")
        sys.exit(1)

    iou, msg = compute_silhouette_iou(args.render_img, args.reference_img)
    passed = iou >= args.threshold

    report = {
        "gate": "G6",
        "measured_iou": round(iou, 4),
        "threshold": args.threshold,
        "status": "PASS" if passed else "FAIL",
        "note": msg,
        "remediation": "Adjust feature proportions or camera view alignment if IoU < 0.90"
    }

    print(json.dumps(report, indent=2))
    sys.exit(0 if passed else 1)


if __name__ == "__main__":
    main()
