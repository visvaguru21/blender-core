"""Versioned, bounded, portable lithophane project archives."""

from __future__ import annotations

import base64
import binascii
from datetime import datetime, timezone
from hashlib import sha256
import io
import json
from pathlib import Path
import tempfile
import zipfile

import numpy as np
from PIL import Image, UnidentifiedImageError

from .filament_db import get_filament_profile
from .optical_dsp import load_and_resample_image
from .spec import LithophaneSpec

SCHEMA_VERSION = 1
MAX_ARCHIVE_BYTES = 96 * 1024 * 1024
MAX_UNCOMPRESSED_BYTES = 160 * 1024 * 1024
FORMATS = {"PNG": ("png", "image/png"), "JPEG": ("jpg", "image/jpeg"), "WEBP": ("webp", "image/webp")}


def _decode_source(data_url: str) -> tuple[bytes, str]:
    if not isinstance(data_url, str) or not data_url.startswith("data:image/") or ";base64," not in data_url:
        raise ValueError("A PNG, JPEG, or WebP image data URL is required")
    try:
        raw = base64.b64decode(data_url.split(";base64,", 1)[1], validate=True)
    except (binascii.Error, ValueError) as exc:
        raise ValueError("Invalid source image encoding") from exc
    if not raw or len(raw) > 24 * 1024 * 1024:
        raise ValueError("Source image must be between 1 byte and 24 MiB")
    try:
        with Image.open(io.BytesIO(raw)) as image:
            fmt = (image.format or "").upper()
            if fmt not in FORMATS or image.width * image.height > 40_000_000:
                raise ValueError("Unsupported or oversized image")
            image.verify()
    except (UnidentifiedImageError, OSError) as exc:
        raise ValueError("Project source image is invalid") from exc
    return raw, fmt


def create_project_archive(data_url: str, spec_dict: dict, *, include_source: bool = True) -> bytes:
    """Create a self-contained editable backup; no paths from input enter the ZIP."""
    if not isinstance(include_source, bool):
        raise ValueError("include_source must be true or false")
    raw, fmt = _decode_source(data_url)
    spec = LithophaneSpec.from_dict(spec_dict)
    extension, _mime = FORMATS[fmt]
    with tempfile.TemporaryDirectory() as directory:
        source = Path(directory) / f"source.{extension}"
        source.write_bytes(raw)
        rgb, _lum, normalization = load_and_resample_image(
            source, spec.width_mm, spec.height_mm, spec.pitch_mm,
            spec.aspect_mode, return_metadata=True,
            rotation_deg=spec.rotation_deg, mirror_horizontal=spec.mirror_horizontal,
        )
    normalized = io.BytesIO()
    Image.fromarray(np.rint(np.clip(rgb, 0, 1) * 255).astype("uint8"), mode="RGB").save(normalized, format="PNG")
    normalized_bytes = normalized.getvalue()
    manifest = {
        "schema_version": SCHEMA_VERSION,
        "engine_version": spec.algorithm_version,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "source_included": bool(include_source),
        "source_format": fmt,
        "source_sha256": sha256(raw).hexdigest(),
        "normalized_png_sha256": sha256(normalized_bytes).hexdigest(),
        "normalization": normalization,
        "spec": spec.to_dict(),
        "filament_snapshot": get_filament_profile(spec.filament_id, strict=True).to_dict(),
    }
    output = io.BytesIO()
    with zipfile.ZipFile(output, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        archive.writestr("project.json", json.dumps(manifest, sort_keys=True, separators=(",", ":")))
        archive.writestr("normalized.png", normalized_bytes)
        if include_source:
            archive.writestr(f"source.{extension}", raw)
    data = output.getvalue()
    if len(data) > MAX_ARCHIVE_BYTES:
        raise ValueError("Project archive exceeds the 96 MiB limit")
    return data


def open_project_archive(data: bytes) -> dict:
    """Inspect entries without extracting and reject unsupported or damaged archives."""
    if not isinstance(data, bytes) or not data or len(data) > MAX_ARCHIVE_BYTES:
        raise ValueError("Project archive is empty or exceeds the 96 MiB limit")
    try:
        with zipfile.ZipFile(io.BytesIO(data)) as archive:
            members = archive.infolist()
            if len(members) > 3 or sum(item.file_size for item in members) > MAX_UNCOMPRESSED_BYTES:
                raise ValueError("Project archive exceeds its entry or decoded-size limit")
            if len({item.filename for item in members}) != len(members):
                raise ValueError("Project archive contains duplicate entries")
            for item in members:
                limit = (1 * 1024 * 1024 if item.filename == "project.json" else
                         128 * 1024 * 1024 if item.filename == "normalized.png" else 24 * 1024 * 1024)
                if item.file_size > limit:
                    raise ValueError("Project archive entry exceeds its size limit")
            names = {item.filename for item in members}
            if "project.json" not in names or "normalized.png" not in names:
                raise ValueError("Project archive is missing required entries")
            manifest = json.loads(archive.read("project.json"))
            if manifest.get("schema_version") != SCHEMA_VERSION:
                raise ValueError("Unsupported project schema version")
            spec = LithophaneSpec.from_dict(manifest["spec"])
            normalized = archive.read("normalized.png")
            if sha256(normalized).hexdigest() != manifest.get("normalized_png_sha256"):
                raise ValueError("Normalized image checksum mismatch")
            with Image.open(io.BytesIO(normalized)) as preview:
                if preview.format != "PNG" or preview.width * preview.height > 40_000_000:
                    raise ValueError("Project normalized image is invalid")
                preview.verify()
            fmt = manifest.get("source_format")
            if fmt not in FORMATS:
                raise ValueError("Unsupported project source format")
            extension, mime = FORMATS[fmt]
            source_name = f"source.{extension}"
            if manifest.get("source_included"):
                if names != {"project.json", "normalized.png", source_name}:
                    raise ValueError("Project archive has unexpected entries")
                source = archive.read(source_name)
                if sha256(source).hexdigest() != manifest.get("source_sha256"):
                    raise ValueError("Source image checksum mismatch")
                with Image.open(io.BytesIO(source)) as image:
                    if image.format != fmt or image.width * image.height > 40_000_000:
                        raise ValueError("Project source image is invalid")
                    image.verify()
                data_url = f"data:{mime};base64,{base64.b64encode(source).decode('ascii')}"
            else:
                if names != {"project.json", "normalized.png"}:
                    raise ValueError("Project archive has unexpected entries")
                data_url = None
            return {
                "manifest": manifest, "spec": spec.to_dict(), "image": data_url,
                "normalized_preview": f"data:image/png;base64,{base64.b64encode(normalized).decode('ascii')}",
                "source_included": bool(data_url),
            }
    except (zipfile.BadZipFile, KeyError, json.JSONDecodeError, UnidentifiedImageError, OSError) as exc:
        raise ValueError("Invalid lithophane project archive") from exc
