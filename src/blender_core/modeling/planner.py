"""Local capability-aware plans. Reference bytes never leave this machine."""

import base64
import io
import math
import re
from .geometry import digest, positive, vector

TECHNIQUES = {
    "box": "primitive mesh",
    "sphere": "UV sphere",
    "cylinder": "capped cylinder",
    "reference_revolve": "silhouette profile and revolve",
}
UNAVAILABLE = [
    "freeform image interpretation",
    "sculpt",
    "UV or texture inference",
    "automatic Boolean assemblies",
    "Geometry Nodes generation",
    "arbitrary instruction execution",
]


def reference_mask(data_url):
    import numpy as np

    if (
        not isinstance(data_url, str)
        or len(data_url) > 400_000
        or not data_url.startswith("data:image/png;base64,")
    ):
        raise ValueError("Supply a local transparent PNG silhouette, at most 300 KB")
    try:
        raw = base64.b64decode(data_url.split(",", 1)[1], validate=True)
        # Check the PNG header before either image decoder allocates pixels.
        import struct

        if raw[:8] != b"\x89PNG\r\n\x1a\n" or len(raw) < 33:
            raise ValueError("Invalid PNG header")
        width, height = struct.unpack(">II", raw[16:24])
        if width * height > 4_000_000 or min(width, height) < 8:
            raise ValueError(
                "Reference must be 8 pixels or larger, at most 4 megapixels"
            )
        if raw[25] != 6:
            raise ValueError(
                "A transparent RGBA silhouette is required; automatic photo segmentation is unavailable"
            )
        try:
            from PIL import Image
        except ImportError:
            # Blender bundles its own image decoder, not Pillow.
            import bpy
            import tempfile
            import os

            fd, path = tempfile.mkstemp(suffix=".png", prefix="blender-core-reference-")
            image = None
            try:
                with os.fdopen(fd, "wb") as file:
                    file.write(raw)
                image = bpy.data.images.load(path, check_existing=False)
                pixels = np.array(image.pixels[:]).reshape(height, width, 4)
                mask = pixels[::-1, :, 3] * 255 > 127
            finally:
                if image is not None:
                    bpy.data.images.remove(image)
                os.unlink(path)
        else:
            with Image.open(io.BytesIO(raw)) as source:
                mask = np.array(source.getchannel("A")) > 127
        scale = min(256 / width, 256 / height, 1)
        target_width = max(1, round(width * scale))
        target_height = max(1, round(height * scale))
        rows = np.minimum(
            height - 1,
            ((np.arange(target_height) + 0.5) * height / target_height).astype(int),
        )
        cols = np.minimum(
            width - 1,
            ((np.arange(target_width) + 0.5) * width / target_width).astype(int),
        )
        mask = mask[np.ix_(rows, cols)]
    except (OSError, TypeError) as exc:
        raise ValueError("Invalid PNG reference") from exc
    if not mask.any() or mask.all():
        raise ValueError("Reference has an empty mask or no transparent background")
    ys, xs = np.nonzero(mask)
    cropped = mask[ys.min() : ys.max() + 1, xs.min() : xs.max() + 1]
    if not cropped.any(axis=1).all():
        raise ValueError(
            "Disconnected height intervals cannot be reconstructed by revolve"
        )
    for row in cropped:
        inds = np.flatnonzero(row)
        if not row[inds[0] : inds[-1] + 1].all():
            raise ValueError(
                "Silhouette contains holes or separate parts; revolve is not a suitable strategy"
            )
    profile = []
    for row in cropped:
        inds = np.flatnonzero(row)
        profile.append(float((inds[-1] - inds[0] + 1) / cropped.shape[1]))
    symmetry = float(np.count_nonzero(cropped != cropped[:, ::-1]) / cropped.size)
    return dict(
        sha256=__import__("hashlib").sha256(raw).hexdigest(),
        mask=cropped.tolist(),
        profile=list(reversed(profile)),
        width_px=cropped.shape[1],
        height_px=cropped.shape[0],
        asymmetry_fraction=symmetry,
    )


def make_plan(request):
    technique = request.get("technique", "auto")
    description = str(request.get("description", "")).lower()
    if technique == "auto":
        choices = []
        if request.get("reference"):
            choices = ["reference_revolve"]
        else:
            keywords = {
                "box": r"\b(box|cube|cuboid|block)\b",
                "sphere": r"\b(sphere|ball|ellipsoid)\b",
                "cylinder": r"\b(cylinder|rod|disk|disc)\b",
            }
            choices = [
                kind
                for kind, pattern in keywords.items()
                if re.search(pattern, description)
            ]
        if len(choices) != 1:
            return dict(
                status="blocked",
                questions=[
                    "Which supported shape should be built: box, sphere/ellipsoid, or cylinder? For a rotational outline, supply a transparent front silhouette."
                ],
                unavailable=UNAVAILABLE,
                request=request,
            )
        if re.search(
            r"\b(hole|hollow|handle|thread|cavity|attachment|gear|hinge)\b", description
        ):
            return dict(
                status="blocked",
                questions=[
                    "The request includes features outside the automatic primitive planner. Which single supported part should be built first, and which features remain unresolved?"
                ],
                unavailable=UNAVAILABLE,
                request=request,
            )
        technique = choices[0]
    if technique not in TECHNIQUES:
        raise ValueError("Choose a supported technique: " + ", ".join(TECHNIQUES))
    text = str(request.get("description", "")).strip()
    if not text or len(text) > 2000:
        raise ValueError("Describe the intended object and important features")
    dimensions = vector(request.get("dimensions_mm"), "dimensions_mm")
    for value in dimensions:
        if positive(value, "dimension") > 10000:
            raise ValueError("Dimensions limited to 10000 mm")
    if (
        technique in {"sphere", "cylinder", "reference_revolve"}
        and abs(dimensions[0] - dimensions[1]) > 1e-6
    ):
        raise ValueError("Rotational techniques require equal X and Y dimensions")
    tolerance = positive(request.get("tolerance_mm", 0.1), "tolerance_mm")
    iterations = request.get("max_iterations", 2)
    seconds = request.get("max_seconds", 20)
    if not isinstance(iterations, int) or not 1 <= iterations <= 3:
        raise ValueError("Iteration limit must be 1–3")
    if not isinstance(seconds, (float, int)) or not 1 <= seconds <= 30:
        raise ValueError("Time budget must be 1–30 seconds")
    ref = (
        reference_mask(request.get("reference"))
        if technique == "reference_revolve"
        else None
    )
    assumptions = [
        "One solid part at the scene origin; existing objects remain unchanged.",
        "The description is recorded; geometry follows the reviewed technique and dimensions.",
        "Neutral material only; requested textures, cavities, attachments and other features are unresolved.",
    ]
    if ref:
        assumptions += [
            "The supplied silhouette is an orthographic front view, upright with Z vertical.",
            "Hidden geometry is inferred as a solid surface of revolution, without cavities.",
            "X/Y diameter and Z height calibrate the image independently; perspective cannot be recovered.",
            "Only alpha silhouette is compared; appearance, landmarks and hidden topology remain unverified.",
        ]
    result = dict(
        status="planned",
        description=text,
        technique=technique,
        unit="mm",
        coordinate_space="BLENDER_WORLD_MM_Z_UP",
        dimensions_mm=dimensions,
        tolerance_mm=tolerance,
        material="neutral",
        important_features=text,
        unchanged="All pre-existing scene objects",
        assumptions=assumptions,
        uncertainties=[
            "General semantic agreement with the description is not machine verified"
        ],
        unavailable=UNAVAILABLE,
        limits=dict(max_iterations=iterations, max_seconds=seconds, max_vertices=18000),
        steps=[
            "Review assumptions",
            "Build " + TECHNIQUES[technique],
            "Render actual Blender geometry",
            "Measure dimensions and compare reference silhouette",
            "Refine within limits",
            "Review or undo",
        ],
        reference=ref,
        validation=dict(
            dimensions="world bounding dimensions",
            silhouette="rendered alpha IoU" if ref else "NOT_APPLICABLE",
            topology="closed mesh edge incidence",
            appearance="BLOCKED",
            semantic_features="BLOCKED",
        ),
        request=request,
    )
    result["plan_id"] = digest(result)
    return result


def compare_masks(reference, candidate):
    import numpy as np

    a = np.asarray(reference, dtype=bool)
    b = np.asarray(candidate, dtype=bool)
    if a.shape != b.shape or a.ndim != 2 or not a.any() or not b.any():
        raise ValueError(
            "Comparison needs matching, nonempty reference and rendered masks"
        )
    return dict(
        silhouette_iou=float(np.logical_and(a, b).sum() / np.logical_or(a, b).sum()),
        reference_pixels=int(a.sum()),
        candidate_pixels=int(b.sum()),
    )


def stop_reason(scores, start_time, now, limits):
    if now - start_time >= limits["max_seconds"]:
        return "time_limit"
    if len(scores) >= limits["max_iterations"]:
        return "iteration_limit"
    if len(scores) > 1 and scores[-1] <= scores[-2] + 0.001:
        return "stalled: no measurable improvement; supply another view or a different strategy"
    if scores and scores[-1] >= 0.97:
        return "silhouette_threshold_met"
    return None
